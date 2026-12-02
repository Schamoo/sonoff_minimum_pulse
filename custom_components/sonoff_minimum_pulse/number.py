"""Expose requested opening and closing values as native number proxies."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.helpers.entity import DeviceInfo

from .const import DOMAIN
from .engine import percentage


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [
            MinimumPulseNumber(entry, kind)
            for kind in ("opening", "closing")
        ]
        + [
            PhysicalPositionNumber(entry, kind)
            for kind in ("opening", "closing")
        ]
    )


class MinimumPulseNumber(NumberEntity):
    """Proxy the target while the engine handles temporary physical movement."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 0.1
    _attr_native_unit_of_measurement = "%"
    _attr_mode = NumberMode.BOX
    _attr_icon = "mdi:valve"

    def __init__(self, entry, kind):
        self.runtime = entry.runtime_data
        self.kind = kind
        self._attr_translation_key = f"pulse_{kind}"
        self._attr_unique_id = f"{entry.entry_id}_{kind}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Sonoff Minimum Pulse",
            model="TRV pulse controller",
        )

    @property
    def native_value(self):
        return getattr(self.runtime.engine, self.kind)

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.runtime.listeners.append(self.async_write_ha_state)
        self.async_on_remove(lambda: self.runtime.listeners.remove(self.async_write_ha_state))

    async def async_set_native_value(self, value):
        self.runtime.engine.request(self.kind, value)
        await self.runtime.persist()
        self.async_write_ha_state()


class PhysicalPositionNumber(NumberEntity):
    """Mirror and forward changes to a physical TRV number entity."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 0.1
    _attr_native_unit_of_measurement = "%"
    _attr_mode = NumberMode.BOX
    _attr_icon = "mdi:valve"

    def __init__(self, entry, kind):
        self.runtime = entry.runtime_data
        self.source_entity = self.runtime.config[
            "opening_entity" if kind == "opening" else "closing_entity"
        ]
        self._attr_translation_key = f"physical_{kind}"
        self._attr_unique_id = f"{entry.entry_id}_physical_{kind}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Sonoff Minimum Pulse",
            model="TRV pulse controller",
        )

    @property
    def native_value(self):
        state = self.runtime.hass.states.get(self.source_entity)
        return percentage(state.state) if state else None

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.runtime.listeners.append(self.async_write_ha_state)
        self.async_on_remove(
            lambda: self.runtime.listeners.remove(self.async_write_ha_state)
        )

    async def async_set_native_value(self, value):
        await self.runtime.hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": self.source_entity, "value": value},
            blocking=True,
        )
