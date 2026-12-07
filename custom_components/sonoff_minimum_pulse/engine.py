"""Serialized paired writes for the minimum movement pulse."""

import asyncio
import logging
import math
from collections.abc import Awaitable, Callable

_LOGGER = logging.getLogger(__name__)


def percentage(value):
    """Return a finite percentage in range, or None for invalid input."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) and 0 <= result <= 100 else None


class PulseEngine:
    """Serialize paired target writes and cancel stale pulse return steps."""

    def __init__(
        self,
        read,
        write,
        persist,
        *,
        opening=None,
        closing=None,
        close_pulse_enabled=True,
        minimum_change_threshold=5,
        movement_pulse_delay=1,
        coalesce=2,
        timeout=15,
    ):
        self.read: Callable[[], tuple] = read
        self.write: Callable[[str, float], Awaitable] = write
        self.persist: Callable[[dict], Awaitable] = persist
        self.minimum_change_threshold = minimum_change_threshold
        self.movement_pulse_delay = movement_pulse_delay
        self.coalesce = coalesce
        self.timeout = timeout
        self.opening = percentage(opening)
        self.closing = percentage(closing)
        self.close_pulse_enabled = close_pulse_enabled
        self.last_movement_direction = None
        self.close_pending = False
        self.opening_revision = 0
        self.revision = 0
        self.wake = asyncio.Event()
        self.demand_changed = asyncio.Event()
        self.opening_changed = asyncio.Event()
        self.task = None
        self.stopped = False
        self.last_applied = None

    def snapshot(self):
        """Persist requested values, not the temporary physical pulse."""
        return {"opening": self.opening, "closing": self.closing}

    def start(self, create_task=asyncio.create_task):
        self.task = create_task(self.run())
        self.wake.set()

    def request(self, kind, value):
        value = percentage(value)
        if kind not in ("opening", "closing") or value is None:
            raise ValueError("Expected an opening or closing percentage")
        if getattr(self, kind) == value:
            return
        if kind == "opening":
            self.opening_revision += 1
            self.opening_changed.set()
            if value == 0:
                self.close_pending = bool(
                    self.close_pulse_enabled and self.opening is not None and self.opening > 0
                )
            elif value > 0:
                self.close_pending = False
        setattr(self, kind, value)
        self.revision += 1
        self.demand_changed.set()
        self.wake.set()

    def recovered(self):
        """Reconcile directly after an unavailable source becomes usable."""
        self.last_applied = None
        self.last_movement_direction = None
        self.wake.set()

    async def stop(self):
        self.stopped = True
        self.demand_changed.set()
        self.opening_changed.set()
        self.wake.set()
        if self.task:
            await self.task
        await self.persist()

    async def _pause_for_demand(self, revision):
        try:
            await asyncio.wait_for(self.demand_changed.wait(), self.movement_pulse_delay)
        except TimeoutError:
            return not self.stopped and revision == self.revision
        return False

    async def _write(self, kind, value, *, allow_stopped=False):
        if self.stopped and not allow_stopped:
            return
        _LOGGER.debug("Forwarding %s=%s", kind, value)
        async with asyncio.timeout(self.timeout):
            await self.write(kind, value)

    async def _restore_pair_on_stop(self, pair, revision):
        if revision != self.revision:
            return
        _LOGGER.info("Restoring target pair %s while stopping", pair)
        await self._write("opening", pair[0], allow_stopped=True)
        await self._write("closing", pair[1], allow_stopped=True)
        self.last_applied = pair

    async def _restore_close_target_on_stop(self):
        if self.opening == 0:
            _LOGGER.info("Restoring fully closed target while stopping")
            await self._write("closing", 100, allow_stopped=True)
            await self._write("opening", 0, allow_stopped=True)
            self.last_applied = (0, 100)
        else:
            await self._restore_pair_on_stop((self.opening, self.closing), self.revision)

    @staticmethod
    def _movement_direction(previous, target):
        opening_change = target[0] - previous[0]
        if opening_change:
            return 1 if opening_change > 0 else -1
        closing_change = target[1] - previous[1]
        if closing_change:
            return -1 if closing_change > 0 else 1
        return 0

    async def _pause_for_opening_change(self, opening_revision):
        try:
            await asyncio.wait_for(
                self.opening_changed.wait(), self.movement_pulse_delay
            )
        except TimeoutError:
            return not self.stopped and opening_revision == self.opening_revision
        return False

    def _cancel_close_pulse(self):
        self.last_applied = None
        _LOGGER.info("Close pulse cancelled by a newer opening target %s", self.opening)

    async def _apply_close_pulse(self):
        opening_revision = self.opening_revision
        self.opening_changed.clear()
        _LOGGER.info("Starting close pulse: opening fully, then closing")
        await self._write("opening", 100)
        if self.stopped:
            await self._restore_close_target_on_stop()
            return False
        if opening_revision != self.opening_revision:
            self._cancel_close_pulse()
            return False
        await self._write("closing", 0)
        if self.stopped:
            await self._restore_close_target_on_stop()
            return False
        if opening_revision != self.opening_revision:
            self._cancel_close_pulse()
            return False
        if not await self._pause_for_opening_change(opening_revision):
            if self.stopped:
                await self._restore_close_target_on_stop()
            else:
                self._cancel_close_pulse()
            return False
        await self._write("closing", 100)
        if self.stopped:
            await self._restore_close_target_on_stop()
            return False
        if opening_revision != self.opening_revision:
            self._cancel_close_pulse()
            return False
        await self._write("opening", 0)
        if self.stopped:
            await self._restore_close_target_on_stop()
            return False
        if opening_revision != self.opening_revision:
            self._cancel_close_pulse()
            return False
        self.close_pending = False
        self.last_applied = (0, 100)
        self.last_movement_direction = -1
        _LOGGER.info("Close pulse complete")
        return True

    async def _apply(self):
        physical = self.read()
        if len(physical) != 2 or any(value is None for value in physical):
            raise RuntimeError("Physical number entities are unavailable")
        if self.opening is None:
            self.opening = physical[0]
        if self.closing is None:
            self.closing = physical[1]
        pair = (self.opening, self.closing)
        revision = self.revision
        await self.persist()
        if self.stopped or revision != self.revision:
            return
        if self.close_pending and self.opening == 0:
            await self._apply_close_pulse()
            return
        if pair == self.last_applied:
            return
        if self.last_applied is None and pair == physical:
            self.last_applied = pair
            return

        previous = self.last_applied if self.last_applied is not None else physical
        direction = self._movement_direction(previous, pair)
        pulse_sequence = None
        if (
            previous is not None
            and max(abs(pair[index] - previous[index]) for index in (0, 1))
            < self.minimum_change_threshold
            and direction != 0
            and (
                self.last_movement_direction is None
                or direction != self.last_movement_direction
            )
        ):
            directions = tuple(
                1 if pair[index] > previous[index] else -1 if pair[index] < previous[index] else 0
                for index in (0, 1)
            )
            impulse = tuple(
                min(
                    100,
                    max(
                        0,
                        pair[index] + directions[index] * self.minimum_change_threshold,
                    ),
                )
                for index in (0, 1)
            )
            if impulse != pair:
                pulse_sequence = (previous, impulse, pair)
                self.demand_changed.clear()
                await self._write("opening", impulse[0])
                if revision != self.revision:
                    self._log_pulse_cancelled(pair)
                    return
                if self.stopped:
                    await self._restore_pair_on_stop(pair, revision)
                    return
                await self._write("closing", impulse[1])
                if revision != self.revision:
                    self._log_pulse_cancelled(pair)
                    return
                if self.stopped:
                    await self._restore_pair_on_stop(pair, revision)
                    return
                if not await self._pause_for_demand(revision):
                    if self.stopped:
                        await self._restore_pair_on_stop(pair, revision)
                    elif revision != self.revision:
                        self._log_pulse_cancelled(pair)
                    return

        await self._write("opening", pair[0])
        if revision != self.revision:
            return
        if self.stopped:
            await self._write("closing", pair[1], allow_stopped=True)
            self.last_applied = pair
            return
        await self._write("closing", pair[1])
        if revision == self.revision:
            self.last_applied = pair
            if direction:
                self.last_movement_direction = direction
            if pulse_sequence is not None:
                previous, impulse, target = pulse_sequence
                message = (
                    "Movement pulse completed: opening %g%% -> %g%% -> %g%%; "
                    "closing %g%% -> %g%% -> %g%%"
                ) % (
                    previous[0],
                    impulse[0],
                    target[0],
                    previous[1],
                    impulse[1],
                    target[1],
                )
                _LOGGER.info(message)

    def _log_pulse_cancelled(self, pair):
        _LOGGER.info(
            "Movement pulse cancelled: target %s superseded by %s",
            pair,
            (self.opening, self.closing),
        )

    async def run(self):
        while not self.stopped:
            await self.wake.wait()
            if self.stopped:
                break
            self.wake.clear()
            while not self.stopped:
                revision = self.revision
                self.wake.clear()
                if self.coalesce:
                    try:
                        await asyncio.wait_for(self.wake.wait(), self.coalesce)
                    except TimeoutError:
                        pass
                    else:
                        continue
                if revision == self.revision:
                    break
            if self.stopped:
                break
            self.wake.clear()
            try:
                await self._apply()
            except Exception:
                _LOGGER.exception("Pulse command failed; retry on demand or source recovery")
            if self.revision != revision:
                self.wake.set()
