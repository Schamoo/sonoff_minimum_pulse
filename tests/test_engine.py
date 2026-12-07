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
    instance = Rig()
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


async def test_same_direction_small_moves_are_direct_and_reversals_pulse():
    instance = Rig()
    await instance.start()
    try:
        instance.engine.request("opening", 21)
        instance.engine.request("closing", 79)
        await instance.settle()
        assert instance.calls == [
            ("opening", 26),
            ("closing", 74),
            ("opening", 21),
            ("closing", 79),
        ]

        instance.calls.clear()
        instance.engine.request("opening", 22)
        instance.engine.request("closing", 78)
        await instance.settle()
        assert instance.calls == [("opening", 22), ("closing", 78)]

        instance.calls.clear()
        instance.engine.request("opening", 21)
        instance.engine.request("closing", 79)
        await instance.settle()
        assert instance.calls == [
            ("opening", 16),
            ("closing", 84),
            ("opening", 21),
            ("closing", 79),
        ]
    finally:
        await instance.engine.stop()


async def test_large_move_sets_direction_for_next_small_change():
    instance = Rig()
    await instance.start()
    try:
        instance.engine.request("opening", 40)
        instance.engine.request("closing", 60)
        await instance.settle()
        assert instance.calls == [("opening", 40), ("closing", 60)]

        instance.calls.clear()
        instance.engine.request("opening", 39)
        instance.engine.request("closing", 61)
        await instance.settle()
        assert instance.calls == [
            ("opening", 34),
            ("closing", 66),
            ("opening", 39),
            ("closing", 61),
        ]
    finally:
        await instance.engine.stop()


async def test_recovery_resets_direction_baseline():
    instance = Rig()
    await instance.start()
    try:
        instance.engine.request("opening", 21)
        instance.engine.request("closing", 79)
        await instance.settle()

        instance.calls.clear()
        instance.engine.recovered()
        instance.engine.request("opening", 20)
        instance.engine.request("closing", 80)
        await instance.settle()
        assert instance.calls == [
            ("opening", 15),
            ("closing", 85),
            ("opening", 20),
            ("closing", 80),
        ]
    finally:
        await instance.engine.stop()


async def test_completed_pulse_logs_value_sequence(caplog):
    instance = Rig(opening=21, closing=79, minimum_change_threshold=10)
    await instance.start()
    try:
        caplog.set_level("INFO", logger="custom_components.sonoff_minimum_pulse.engine")
        instance.engine.request("opening", 28)
        instance.engine.request("closing", 72)
        await instance.settle()

        message = (
            "Movement pulse completed: opening 21% -> 38% -> 28%; "
            "closing 79% -> 62% -> 72%"
        )
        assert message in caplog.text
    finally:
        await instance.engine.stop()


@pytest.mark.parametrize("opening,closing", [(25, 75), (26, 74)])
async def test_threshold_or_larger_change_is_direct(rig, opening, closing):
    rig.engine.request("opening", opening)
    rig.engine.request("closing", closing)
    await rig.settle()
    assert rig.calls == [("opening", opening), ("closing", closing)]


async def test_closing_to_zero_runs_full_open_delay_full_close():
    instance = Rig()
    await instance.start()
    try:
        instance.engine.request("opening", 0)
        instance.engine.request("closing", 100)
        await instance.settle()
        assert instance.calls == [
            ("opening", 100),
            ("closing", 0),
            ("closing", 100),
            ("opening", 0),
        ]
    finally:
        await instance.engine.stop()


async def test_close_pulse_is_not_run_when_disabled():
    instance = Rig(close_pulse_enabled=False)
    await instance.start()
    try:
        instance.engine.request("opening", 0)
        instance.engine.request("closing", 100)
        await instance.settle()
        assert instance.calls == [("opening", 0), ("closing", 100)]
    finally:
        await instance.engine.stop()


async def test_close_pulse_is_not_run_on_start_with_zero_opening():
    instance = Rig(opening=0, closing=100)
    await instance.start()
    try:
        assert instance.calls == []
    finally:
        await instance.engine.stop()


async def test_new_opening_target_cancels_close_pulse_and_restores_target(rig):
    rig.engine.movement_pulse_delay = 0.08
    rig.engine.request("opening", 0)
    rig.engine.request("closing", 100)
    await asyncio.sleep(0.015)
    assert rig.calls == [("opening", 100), ("closing", 0)]

    rig.engine.request("opening", 20)
    rig.engine.request("closing", 80)
    await asyncio.sleep(0.12)
    assert rig.calls == [
        ("opening", 100),
        ("closing", 0),
        ("opening", 20),
        ("closing", 80),
    ]


@pytest.mark.parametrize(
    "start,target,impulse",
    [((98, 2), (99, 1), (100, 0)), ((2, 98), (1, 99), (0, 100))],
)
async def test_impulse_is_clamped(start, target, impulse):
    instance = Rig(opening=start[0], closing=start[1])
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


async def test_stopping_during_pulse_wait_restores_requested_pair():
    instance = Rig()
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


async def test_rapid_requests_coalesce_to_latest_pair(rig):
    for value in range(1, 100):
        rig.engine.request("opening", value)
        rig.engine.request("closing", 100 - value)
    await rig.settle()
    assert rig.calls == [("opening", 99), ("closing", 1)]
