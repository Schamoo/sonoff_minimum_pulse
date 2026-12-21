"""Unit tests for serialized paired pulse writes."""

import asyncio
from copy import deepcopy

import pytest

from custom_components.sonoff_minimum_pulse.engine import PulseEngine


class Rig:
    def __init__(self, *, opening=20, closing=80, **kwargs):
        self.physical = [opening, closing]
        self.calls = []
        self.fail = False
        self.engine = PulseEngine(
            self.read,
            self.write,
            self.persist,
            opening=opening,
            closing=closing,
            coalesce=0.003,
            movement_pulse_delay=0.015,
            **kwargs,
        )
        self.saved = None

    def read(self):
        return tuple(self.physical)

    async def write(self, kind, value):
        self.calls.append((kind, value))
        if self.fail:
            raise RuntimeError("Disconnected")
        self.physical[kind == "closing"] = value

    async def persist(self):
        self.saved = deepcopy(self.engine.snapshot())

    async def settle(self):
        await asyncio.sleep(0.06)

    async def start(self):
        self.engine.start()
        await self.settle()
        self.calls.clear()


@pytest.fixture
async def rig():
    instance = Rig(minimum_change_threshold=5)
    await instance.start()
    yield instance
    await instance.engine.stop()


async def test_initial_pair_matches_physical_without_writes(rig):
    assert rig.calls == []
    assert rig.engine.last_applied == (20.0, 80.0)


async def test_small_opening_change_writes_pair_then_target(rig):
    rig.engine.request("opening", 21)
    rig.engine.request("closing", 79)
    await rig.settle()
    assert rig.calls == [
        ("opening", 26),
        ("closing", 74),
        ("opening", 21),
        ("closing", 79),
    ]


async def test_small_closing_change_boosts_both_directions(rig):
    rig.engine.request("opening", 19)
    rig.engine.request("closing", 81)
    await rig.settle()
    assert rig.calls == [
        ("opening", 14),
        ("closing", 86),
        ("opening", 19),
        ("closing", 81),
    ]


async def test_four_point_change_pulses(rig):
    rig.engine.request("opening", 24)
    rig.engine.request("closing", 76)
    await rig.settle()
    assert rig.calls == [
        ("opening", 29),
        ("closing", 71),
        ("opening", 24),
        ("closing", 76),
    ]


async def test_completed_pulse_logs_value_sequence(caplog):
    instance = Rig(opening=21, closing=79, minimum_change_threshold=10)
    await instance.start()
    try:
        caplog.set_level("INFO", logger="custom_components.sonoff_minimum_pulse.engine")
        instance.engine.request("opening", 28)
        instance.engine.request("closing", 72)
        await instance.settle()

        message = "Movement pulse completed: opening 21% -> 38% -> 28%; closing 79% -> 62% -> 72%"
        assert message in caplog.text
    finally:
        await instance.engine.stop()


@pytest.mark.parametrize("opening,closing", [(25, 75), (30, 70)])
async def test_threshold_or_larger_change_is_direct(rig, opening, closing):
    rig.engine.request("opening", opening)
    rig.engine.request("closing", closing)
    await rig.settle()
    assert rig.calls == [("opening", opening), ("closing", closing)]


@pytest.mark.parametrize("opening", [0, 4, 24])
async def test_stored_close_never_opens_on_start(opening):
    instance = Rig(opening=0, closing=100)
    instance.physical = [opening, 100 - opening]
    instance.engine.start()
    await instance.settle()
    try:
        assert instance.calls == ([("opening", 0), ("closing", 100)] if opening else [])
    finally:
        await instance.engine.stop()


async def test_recovery_reconciles_close_directly(rig):
    rig.engine.request("opening", 0)
    rig.engine.request("closing", 100)
    rig.engine.recovered()
    await rig.settle()
    assert rig.calls == [("opening", 0), ("closing", 100)]


@pytest.mark.parametrize("threshold", [0, 5, 10])
async def test_bt_bump_is_independent_of_threshold(threshold):
    instance = Rig(opening=4, closing=96, minimum_change_threshold=threshold)
    await instance.start()
    try:
        instance.engine.request("opening", 0)
        instance.engine.request("closing", 100)
        await instance.settle()
        assert instance.calls == [
            ("opening", 14),
            ("closing", 86),
            ("opening", 0),
            ("closing", 100),
        ]
    finally:
        await instance.engine.stop()


async def test_new_opening_target_cancels_bt_bump_and_restores_target():
    instance = Rig(opening=4, closing=96)
    await instance.start()
    try:
        instance.engine.movement_pulse_delay = 0.08
        instance.engine.request("opening", 0)
        instance.engine.request("closing", 100)
        await asyncio.sleep(0.015)
        assert instance.calls == [("opening", 14), ("closing", 86)]

        instance.engine.request("opening", 20)
        instance.engine.request("closing", 80)
        await asyncio.sleep(0.12)
        assert instance.calls == [
            ("opening", 14),
            ("closing", 86),
            ("opening", 20),
            ("closing", 80),
        ]
    finally:
        await instance.engine.stop()


@pytest.mark.parametrize(
    "start,target,impulse",
    [((98, 2), (99, 1), (100, 0)), ((8, 92), (6, 94), (0, 100))],
)
async def test_impulse_is_clamped(start, target, impulse):
    instance = Rig(opening=start[0], closing=start[1], minimum_change_threshold=10)
    await instance.start()
    try:
        instance.engine.request("opening", target[0])
        instance.engine.request("closing", target[1])
        await instance.settle()
        assert instance.calls == [
            ("opening", impulse[0]),
            ("closing", impulse[1]),
            ("opening", target[0]),
            ("closing", target[1]),
        ]
        assert all(0 <= value <= 100 for _, value in instance.calls)
    finally:
        await instance.engine.stop()


async def test_new_target_cancels_stale_return_and_restarts_pulse(rig):
    rig.engine.movement_pulse_delay = 0.08
    rig.engine.request("opening", 21)
    rig.engine.request("closing", 79)
    await asyncio.sleep(0.015)
    assert rig.calls == [("opening", 26), ("closing", 74)]
    rig.engine.request("opening", 22)
    rig.engine.request("closing", 78)
    await asyncio.sleep(0.12)
    assert rig.calls == [
        ("opening", 26),
        ("closing", 74),
        ("opening", 27),
        ("closing", 73),
        ("opening", 22),
        ("closing", 78),
    ]


async def test_new_target_during_pulse_wait_never_writes_old_target(rig):
    rig.engine.movement_pulse_delay = 0.08
    rig.engine.request("opening", 21)
    rig.engine.request("closing", 79)
    await asyncio.sleep(0.015)
    rig.engine.request("opening", 23)
    rig.engine.request("closing", 77)
    await asyncio.sleep(0.12)
    assert ("opening", 21) not in rig.calls
    assert ("closing", 79) not in rig.calls
    assert rig.calls[-4:] == [
        ("opening", 28),
        ("closing", 72),
        ("opening", 23),
        ("closing", 77),
    ]


async def test_return_to_previous_target_during_pulse_restores_pair(rig):
    rig.engine.movement_pulse_delay = 5
    rig.engine.request("opening", 21)
    rig.engine.request("closing", 79)
    await rig.settle()
    assert rig.physical == [26, 74]

    rig.engine.request("opening", 20)
    rig.engine.request("closing", 80)
    await rig.settle()
    assert rig.calls[2:] == [("opening", 20), ("closing", 80)]
    assert rig.physical == [20, 80]


async def test_stopping_during_pulse_wait_restores_requested_pair():
    instance = Rig(minimum_change_threshold=5)
    await instance.start()
    instance.engine.movement_pulse_delay = 0.08
    instance.engine.request("opening", 21)
    instance.engine.request("closing", 79)
    await asyncio.sleep(0.015)
    assert instance.calls == [("opening", 26), ("closing", 74)]
    await instance.engine.stop()
    assert instance.calls[-2:] == [("opening", 21), ("closing", 79)]
    assert instance.physical == [21.0, 79.0]


async def test_write_failure_is_logged_and_does_not_spin(rig, caplog):
    caplog.set_level("ERROR")
    rig.fail = True
    rig.engine.request("opening", 21)
    rig.engine.request("closing", 79)
    await rig.settle()
    assert rig.calls == [("opening", 26)]
    assert "Pulse command failed" in caplog.text


async def test_same_request_retries_failed_write_once(rig):
    rig.fail = True
    rig.engine.request("opening", 40)
    await rig.settle()
    assert rig.calls == [("opening", 40)]

    rig.fail = False
    rig.engine.request("opening", 40)
    await rig.settle()
    assert rig.physical == [40, 80]
    rig.engine.request("opening", 40)
    await rig.settle()
    assert rig.calls == [("opening", 40), ("opening", 40), ("closing", 80)]


async def test_rapid_requests_coalesce_to_latest_pair(rig):
    for value in range(1, 100):
        rig.engine.request("opening", value)
        rig.engine.request("closing", 100 - value)
    await rig.settle()
    assert rig.calls == [("opening", 99), ("closing", 1)]


@pytest.mark.parametrize(
    "start,target,impulse",
    [
        (27, 0, 37),
        (4, 0, 14),
        (6, 5, 16),
        (8, 6, 1),
        (89, 0, 99),
        (90, 0, None),
        (100, 5, None),
        (27, 6, None),
        (27, 28, 33),
        (27, 26, 21),
        (27, 32, None),
        (0, 30, None),
    ],
)
async def test_default_bt_bump_and_minimum_pulses(start, target, impulse):
    rig = Rig(opening=start, closing=100 - start)
    await rig.start()
    try:
        rig.engine.request("opening", target)
        rig.engine.request("closing", 100 - target)
        await rig.settle()
        expected = []
        if impulse is not None:
            expected.extend([("opening", impulse), ("closing", 100 - impulse)])
        assert rig.calls == expected + [("opening", target), ("closing", 100 - target)]
        assert rig.saved == {"opening": target, "closing": 100 - target, "corrections": 0}
    finally:
        await rig.engine.stop()


async def test_superseding_close_does_not_repeat_bt_bump(rig):
    rig.engine.movement_pulse_delay = 5
    rig.engine.request("opening", 5)
    rig.engine.request("closing", 95)
    await rig.settle()
    assert rig.calls == [("opening", 30), ("closing", 70)]
    rig.engine.request("opening", 0)
    rig.engine.request("closing", 100)
    await rig.settle()
    assert rig.calls[2:] == [("opening", 0), ("closing", 100)]


@pytest.fixture
def fast_check(monkeypatch):
    monkeypatch.setattr("custom_components.sonoff_minimum_pulse.engine.VERIFY_DELAY", 0.02)


@pytest.mark.parametrize("kind", ["opening", "closing"])
async def test_correct_dropped_final_write_without_repeating_bump(rig, fast_check, kind, caplog):
    async def drop_once(key, value):
        if key == kind and value == (0 if key == "opening" else 100):
            rig.calls.append((key, value))
            rig.engine.write = rig.write
            return
        await rig.write(key, value)

    rig.engine.valve_name = "Kinderzimmer"
    rig.engine.write = drop_once
    rig.engine.request("opening", 0)
    rig.engine.request("closing", 100)
    await asyncio.sleep(0.13)
    close = [("opening", 0), ("closing", 100)]
    assert rig.calls == [("opening", 30), ("closing", 70)] + close * 2
    assert rig.physical == [0, 100]
    assert rig.saved["corrections"] == 1
    assert "Kinderzimmer" in caplog.text
    assert "reported" in caplog.text


@pytest.mark.parametrize("reported", [(31, 69), (29, 71), (30, 70), (None, 70)])
async def test_no_retry_within_tolerance_or_unavailable(rig, fast_check, reported):
    rig.engine.request("opening", 30)
    rig.engine.request("closing", 70)
    await asyncio.sleep(0.012)
    rig.physical[:] = reported
    await rig.settle()
    assert rig.calls == [("opening", 30), ("closing", 70)]
    assert rig.engine.corrections == 0


async def test_persistent_mismatch_stops_after_two_attempts(rig, fast_check, caplog):
    async def ignore(kind, value):
        rig.calls.append((kind, value))

    rig.engine.write = ignore
    rig.engine.request("opening", 30)
    rig.engine.request("closing", 70)
    await asyncio.sleep(0.16)
    assert rig.calls == [("opening", 30), ("closing", 70)] * 3
    assert rig.saved["corrections"] == 2
    assert "still mismatched" in caplog.text


async def test_verify_skips_superseded_target(rig, fast_check):
    rig.engine.request("opening", 30)
    rig.engine.request("closing", 70)
    await asyncio.sleep(0.012)
    rig.physical[:] = [20, 80]
    rig.engine.request("opening", 40)
    rig.engine.request("closing", 60)
    await rig.settle()
    assert rig.calls == [("opening", 30), ("closing", 70), ("opening", 40), ("closing", 60)]
    assert rig.engine.corrections == 0


async def test_new_target_interrupts_correction_between_writes(rig, fast_check):
    async def change_during_retry(kind, value):
        await rig.write(kind, value)
        if len(rig.calls) == 2:
            rig.physical[1] = 80
        if len(rig.calls) == 3:
            rig.engine.request("opening", 40)
            rig.engine.request("closing", 60)

    rig.engine.write = change_during_retry
    rig.engine.request("opening", 30)
    rig.engine.request("closing", 70)
    await asyncio.sleep(0.12)
    assert rig.calls[2:] == [("opening", 30), ("opening", 40), ("closing", 60)]
    assert rig.saved["corrections"] == 1


async def test_failed_closing_service_corrected_directly(rig, fast_check):
    async def fail_once(kind, value):
        if kind == "closing":
            rig.engine.write = rig.write
            raise TimeoutError
        await rig.write(kind, value)

    rig.engine.write = fail_once
    rig.engine.request("opening", 30)
    rig.engine.request("closing", 70)
    await asyncio.sleep(0.12)
    assert rig.calls == [("opening", 30), ("opening", 30), ("closing", 70)]
    assert rig.saved["corrections"] == 1
    assert rig.engine.last_applied == (30, 70)


async def test_correction_suppressed_during_pulse_and_stop(rig, fast_check):
    rig.engine.movement_pulse_delay = 5
    rig.engine.request("opening", 0)
    rig.engine.request("closing", 100)
    await rig.settle()
    assert rig.calls == [("opening", 30), ("closing", 70)]
    await rig.engine.stop()
    assert rig.calls[2:] == [("opening", 0), ("closing", 100)]
    assert rig.engine.corrections == 0


async def test_failed_corrections_are_bounded(rig, fast_check, caplog):
    rig.fail = True
    rig.engine.request("opening", 40)
    await asyncio.sleep(0.16)
    assert rig.calls == [("opening", 40)] * 3
    assert rig.saved["corrections"] == 2
    assert "still mismatched" in caplog.text
