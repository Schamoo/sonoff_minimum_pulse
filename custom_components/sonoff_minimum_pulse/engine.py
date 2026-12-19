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
        minimum_change_threshold=5,
        close_pulse_enabled=True,
        movement_pulse_delay=5,
        coalesce=2,
        timeout=15,
    ):
        self.read: Callable[[], tuple] = read
        self.write: Callable[[str, float], Awaitable] = write
        self.persist: Callable[[dict], Awaitable] = persist
        self.close_pulse_enabled = close_pulse_enabled
        self.minimum_change_threshold = minimum_change_threshold
        self.movement_pulse_delay = movement_pulse_delay
        self.coalesce = coalesce
        self.timeout = timeout
        self.opening = percentage(opening)
        self.closing = percentage(closing)
        self.revision = 0
        self.wake = asyncio.Event()
        self.demand_changed = asyncio.Event()
        self.task = None
        self.stopped = False
        self.last_applied = None
        self._pair_incomplete = False
        self._apply_failed = False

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
            if self._apply_failed:
                self.wake.set()
            return
        setattr(self, kind, value)
        self.revision += 1
        self.demand_changed.set()
        self.wake.set()

    def recovered(self):
        """Reconcile directly after an unavailable source becomes usable."""
        self.last_applied = None
        self.wake.set()

    async def stop(self):
        self.stopped = True
        self.demand_changed.set()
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
        previous = self.last_applied if self.last_applied is not None else physical
        if pair == previous and not self._pair_incomplete:
            self.last_applied = pair
            return

        # A cancelled pulse or partial write can leave the valve off the last target.
        self._pair_incomplete = True
        pulse_sequence = None
        if pair == (0, 100) and self.close_pulse_enabled:
            # Reconcile a stored close directly on startup or source recovery.
            if self.last_applied is not None and 0 < previous[0] < 100:
                pulse_sequence = (previous, (100, 0), pair)
        elif pair == (0, 100) and 0 < previous[0] < self.minimum_change_threshold:
            impulse = (
                min(100, previous[0] + self.minimum_change_threshold),
                max(0, previous[1] - self.minimum_change_threshold),
            )
            pulse_sequence = (previous, impulse, pair)
        elif (
            max(abs(pair[index] - previous[index]) for index in (0, 1))
            < self.minimum_change_threshold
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

        if pulse_sequence is not None:
            previous, impulse, target = pulse_sequence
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
            self._pair_incomplete = False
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
            self._apply_failed = False
            try:
                await self._apply()
            except Exception:
                self._apply_failed = True
                _LOGGER.exception("Pulse command failed; retry on demand or source recovery")
            if self.revision != revision:
                self.wake.set()
