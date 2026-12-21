"""Serialized paired writes for the minimum movement pulse."""

import asyncio
import logging
import math
from collections.abc import Awaitable, Callable

from .const import COALESCE_DELAY, DEFAULTS, MINIMUM_CHANGE_THRESHOLD, MOVEMENT_PULSE_DELAY

_LOGGER = logging.getLogger(__name__)

VERIFY_DELAY = 5
POSITION_TOLERANCE = 1
MAX_CORRECTIONS = 2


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
        valve_name="TRV",
        corrections=0,
        opening=None,
        closing=None,
        minimum_change_threshold=DEFAULTS[MINIMUM_CHANGE_THRESHOLD],
        movement_pulse_delay=DEFAULTS[MOVEMENT_PULSE_DELAY],
        coalesce=DEFAULTS[COALESCE_DELAY],
        timeout=15,
    ):
        self.read: Callable[[], tuple] = read
        self.write: Callable[[str, float], Awaitable] = write
        self.persist: Callable[[], Awaitable] = persist
        self.minimum_change_threshold = minimum_change_threshold
        self.movement_pulse_delay = movement_pulse_delay
        self.coalesce = coalesce
        self.timeout = timeout
        self.valve_name = valve_name
        self.corrections = corrections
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
        return {
            "opening": self.opening,
            "closing": self.closing,
            "corrections": self.corrections,
        }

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
        settled = self.last_applied is not None and not self._pair_incomplete
        self._pair_incomplete = True
        pulse_sequence = None
        if pair[0] <= 5 and pair[0] < previous[0]:
            # Never repeat a bump on a retry, recovery or superseding close.
            if settled and previous[0] < 90:
                bump = previous[0] + 10
                pulse_sequence = (previous, (bump, 100 - bump), pair)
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
            return pair

    async def _verify_target(self, pair, revision):
        """Check settled HA number states in the same worker that writes pulses."""
        for attempt in range(MAX_CORRECTIONS + 1):
            if self.stopped or revision != self.revision:
                return
            try:
                await asyncio.wait_for(self.wake.wait(), VERIFY_DELAY)
                return  # New demand, recovery or shutdown.
            except TimeoutError:
                pass
            if self.stopped or revision != self.revision or self.wake.is_set():
                return

            reported = self.read()
            if None in reported:
                _LOGGER.warning("%s: valve feedback unavailable for %s", self.valve_name, pair)
                return  # The source recovery event will reconcile the pair.
            if all(
                abs(actual - target) <= POSITION_TOLERANCE
                for actual, target in zip(reported, pair, strict=True)
            ):
                self.last_applied = pair
                self._pair_incomplete = False
                self._apply_failed = False
                return
            if attempt == MAX_CORRECTIONS:
                _LOGGER.error(
                    "%s: opening/closing still mismatched after %d corrections, "
                    "expected %s, reported %s",
                    self.valve_name,
                    attempt,
                    pair,
                    reported,
                )
                return

            _LOGGER.warning(
                "%s: opening/closing mismatch, expected %s, reported %s, correction %d/%d",
                self.valve_name,
                pair,
                reported,
                attempt + 1,
                MAX_CORRECTIONS,
            )
            self.corrections += 1
            self._pair_incomplete = True
            try:
                await self._write("opening", pair[0])
                if revision != self.revision or self.wake.is_set():
                    return
                await self._write("closing", pair[1])
                if revision == self.revision:
                    self.last_applied = pair
                    self._pair_incomplete = False
            except Exception:
                _LOGGER.exception("%s: correction write failed", self.valve_name)
            finally:
                await self.persist()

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
                pair = await self._apply()
            except Exception:
                self._apply_failed = True
                _LOGGER.exception("%s: Pulse command failed", self.valve_name)
                pair = (self.opening, self.closing) if self._pair_incomplete else None
            if pair is not None:
                try:
                    await self._verify_target(pair, revision)
                except Exception:
                    _LOGGER.exception("%s: valve verification failed", self.valve_name)
            if self.revision != revision:
                self.wake.set()
