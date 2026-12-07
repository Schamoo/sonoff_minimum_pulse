"""Exercise proxy setup and the physical number service path."""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.components.number import DATA_COMPONENT, NumberEntity
from homeassistant.core import CoreState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sonoff_minimum_pulse import PulseRuntime, _options_updated
from custom_components.sonoff_minimum_pulse.config_flow import resolve_input, schema
from custom_components.sonoff_minimum_pulse.const import (
    CLOSE_PULSE_ENABLED,
    COALESCE_DELAY,
    DEVICE_ID,
    DOMAIN,
)
from custom_components.sonoff_minimum_pulse.discovery import discover_trvs

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@pytest.fixture
async def source_numbers(hass):
    calls = []

    class PhysicalNumber(NumberEntity):
        _attr_should_poll = False
        _attr_native_min_value = 0
        _attr_native_max_value = 100
        _attr_native_step = 0.1

        def __init__(self, entity_id, value):
            self.entity_id = entity_id
            self._attr_unique_id = entity_id
            self._attr_native_value = value
            self._attr_translation_key = (
                "valve_opening_degree" if entity_id.endswith("open") else "valve_closing_degree"
            )
            self._attr_device_info = DeviceInfo(
                identifiers={("test", "physical_trv")},
                manufacturer="Sonoff",
                model="TRVZB",
                model_id="TRVZB",
            )

        async def async_set_native_value(self, value):
            calls.append((self.entity_id, value))
            self._attr_native_value = value
            self.async_write_ha_state()

    await async_setup_component(hass, "number", {})
    await hass.data[DATA_COMPONENT].async_add_entities(
        [
            PhysicalNumber("number.source_open", 20),
            PhysicalNumber("number.source_close", 80),
        ]
    )
    return calls


async def test_options_default_threshold_and_pulse_delay(hass):
    defaults = {
        key.schema: key.default()
        for key in schema(hass, {}).schema
        if key.schema
        in (
            "minimum_change_threshold",
            "movement_pulse_delay",
            CLOSE_PULSE_ENABLED,
            COALESCE_DELAY,
        )
    }
    assert defaults["minimum_change_threshold"] == 10
    assert defaults["movement_pulse_delay"] == 5
    assert defaults[CLOSE_PULSE_ENABLED] is True
    assert defaults[COALESCE_DELAY] == 2


async def test_options_use_whole_number_steps(hass):
    fields = schema(hass, {}).schema

    for key in ("minimum_change_threshold", "movement_pulse_delay", COALESCE_DELAY):
        selector = next(value for field, value in fields.items() if field.schema == key)
        assert selector.config["step"] == 1


async def test_selected_trv_resolves_its_valve_number_pair(hass, source_numbers):
    registry = er.async_get(hass)
    opening_row = registry.async_get("number.source_open")
    resolved, error = resolve_input(
        hass,
        {
            DEVICE_ID: opening_row.device_id,
            "minimum_change_threshold": 10,
            "movement_pulse_delay": 5,
            "close_pulse_enabled": True,
            "coalesce_delay": 2,
        },
    )

    assert error is None
    assert resolved[DEVICE_ID] == opening_row.device_id
    assert resolved["opening_entity"] == "number.source_open"
    assert resolved["closing_entity"] == "number.source_close"
    runtime = PulseRuntime(hass, MockConfigEntry(domain=DOMAIN, data=resolved), {})
    assert runtime.config["opening_entity"] == "number.source_open"
    assert runtime.config["closing_entity"] == "number.source_close"
    assert runtime.engine.coalesce == 2


async def test_retargeted_trv_updates_config_entry_title(hass, source_numbers, monkeypatch):
    opening_row = er.async_get(hass).async_get("number.source_open")
    expected_title = discover_trvs(hass)[opening_row.device_id].name
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Previous TRV",
        data={"opening_entity": "number.old_open", "closing_entity": "number.old_close"},
        options={
            DEVICE_ID: opening_row.device_id,
            "opening_entity": "number.source_open",
            "closing_entity": "number.source_close",
        },
    )
    entry.add_to_hass(hass)
    entry.runtime_data = Mock(
        config={
            "opening_entity": "number.old_open",
            "closing_entity": "number.old_close",
        }
    )
    entry.runtime_data.remove_options_listener = Mock()
    reload = AsyncMock()
    monkeypatch.setattr(hass.config_entries, "async_reload", reload)

    await _options_updated(hass, entry)

    assert entry.title == expected_title
    entry.runtime_data.remove_options_listener.assert_called_once()
    reload.assert_awaited_once_with(entry.entry_id)


async def test_physical_position_numbers_mirror_and_write_through(hass, source_numbers):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "opening_entity": "number.source_open",
            "closing_entity": "number.source_close",
            "minimum_change_threshold": 10,
            "movement_pulse_delay": 5,
            "coalesce_delay": 2,
        },
    )
    entry.add_to_hass(hass)
    hass.set_state(CoreState.running)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    opening_number = next(
        row.entity_id for row in entities if row.unique_id.endswith("_physical_opening")
    )
    closing_number = next(
        row.entity_id for row in entities if row.unique_id.endswith("_physical_closing")
    )
    assert float(hass.states.get(opening_number).state) == 20
    assert float(hass.states.get(closing_number).state) == 80
    assert hass.states.get(opening_number).attributes["unit_of_measurement"] == "%"

    await hass.services.async_call(
        "number", "set_value", {"entity_id": "number.source_open", "value": 31}, blocking=True
    )
    await hass.services.async_call(
        "number", "set_value", {"entity_id": "number.source_close", "value": 67}, blocking=True
    )
    await hass.async_block_till_done()

    assert float(hass.states.get(opening_number).state) == 31
    assert float(hass.states.get(closing_number).state) == 67

    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": opening_number, "value": 34},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert source_numbers[-1] == ("number.source_open", 34)
    assert float(hass.states.get(opening_number).state) == 34
    await hass.config_entries.async_unload(entry.entry_id)


async def test_proxy_pair_pulses_on_first_direction_and_reversal(hass, source_numbers):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "opening_entity": "number.source_open",
            "closing_entity": "number.source_close",
            "minimum_change_threshold": 5,
            "movement_pulse_delay": 0.02,
            "coalesce_delay": 0.003,
        },
    )
    entry.add_to_hass(hass)
    hass.set_state(CoreState.running)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    proxies = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    opening = next(row.entity_id for row in proxies if row.unique_id.endswith("_opening"))
    closing = next(row.entity_id for row in proxies if row.unique_id.endswith("_closing"))
    opening_number = next(
        row.entity_id for row in proxies if row.unique_id.endswith("_physical_opening")
    )
    await hass.services.async_call(
        "number", "set_value", {"entity_id": opening, "value": 21}, blocking=True
    )
    await hass.services.async_call(
        "number", "set_value", {"entity_id": closing, "value": 79}, blocking=True
    )
    await asyncio.sleep(0.1)
    await hass.services.async_call(
        "number", "set_value", {"entity_id": opening, "value": 20}, blocking=True
    )
    await hass.services.async_call(
        "number", "set_value", {"entity_id": closing, "value": 80}, blocking=True
    )
    await asyncio.sleep(0.1)

    assert source_numbers == [
        ("number.source_open", 26),
        ("number.source_close", 74),
        ("number.source_open", 21),
        ("number.source_close", 79),
        ("number.source_open", 16),
        ("number.source_close", 84),
        ("number.source_open", 20),
        ("number.source_close", 80),
    ]
    assert float(hass.states.get(opening).state) == 20
    assert float(hass.states.get(closing).state) == 80
    assert float(hass.states.get(opening_number).state) == 20
    await hass.config_entries.async_unload(entry.entry_id)
