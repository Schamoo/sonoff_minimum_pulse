"""Per-valve diagnostics for automatic target corrections."""

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.helpers.entity import DeviceInfo

from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    """Expose the correction attempt counter on the pulse device."""
    async_add_entities([ValveCorrections(entry)])


class ValveCorrections(SensorEntity):
    """Count direct retries, including attempts that fail."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "corrections"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(self, entry):
        self.runtime = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_corrections"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Sonoff Minimum Pulse",
            model="TRV pulse controller",
        )

    @property
    def native_value(self):
        return self.runtime.engine.corrections

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.runtime.listeners.append(self.async_write_ha_state)
        self.async_on_remove(lambda: self.runtime.listeners.remove(self.async_write_ha_state))
