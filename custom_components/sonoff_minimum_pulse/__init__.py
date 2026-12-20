"""Sonoff TRV minimum movement pulse integration."""

import asyncio

from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, Platform
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store

from .const import (
    CLOSING_ENTITY,
    COALESCE_DELAY,
    DEFAULTS,
    DEVICE_ID,
    DOMAIN,
    MINIMUM_CHANGE_THRESHOLD,
    MOVEMENT_PULSE_DELAY,
    OPENING_ENTITY,
)
from .discovery import configured_device_id, discover_trvs
from .engine import PulseEngine, percentage

PLATFORMS = [Platform.NUMBER, Platform.SENSOR]


class PulseRuntime:
    """Adapt the serialized pulse engine to HA number services and storage."""

    def __init__(self, hass, entry, saved):
        self.hass = hass
        self.entry = entry
        self.config = DEFAULTS | entry.data | entry.options
        device_id = configured_device_id(hass, self.config)
        trv = discover_trvs(hass).get(device_id)
        if trv is not None:
            self.config |= {
                DEVICE_ID: device_id,
                OPENING_ENTITY: trv.opening,
                CLOSING_ENTITY: trv.closing,
            }
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.save_lock = asyncio.Lock()
        self.listeners = []
        self.unsubscribers = []
        self.options_unsubscribe = None
        self.engine = PulseEngine(
            self.read,
            self.write,
            self.persist,
            valve_name=entry.title,
            corrections=saved.get("corrections", 0) if saved.get(DEVICE_ID) == device_id else 0,
            opening=saved.get("opening"),
            closing=saved.get("closing"),
            coalesce=self.config[COALESCE_DELAY],
            minimum_change_threshold=self.config[MINIMUM_CHANGE_THRESHOLD],
            movement_pulse_delay=self.config[MOVEMENT_PULSE_DELAY],
        )

    def read(self):
        values = []
        for key in (OPENING_ENTITY, CLOSING_ENTITY):
            state = self.hass.states.get(self.config[key])
            values.append(percentage(state.state) if state else None)
        return tuple(values)

    async def write(self, kind, value):
        if None in self.read():
            raise RuntimeError("Physical number entities are unavailable")
        entity_id = self.config[OPENING_ENTITY if kind == "opening" else CLOSING_ENTITY]
        await self.hass.services.async_call(
            "number", "set_value", {"entity_id": entity_id, "value": value}, blocking=True
        )

    async def persist(self):
        async with self.save_lock:
            await self.store.async_save(
                self.engine.snapshot() | {DEVICE_ID: self.config.get(DEVICE_ID)}
            )
        self.notify()

    @callback
    def notify(self):
        for listener in tuple(self.listeners):
            listener()

    @callback
    def start(self, _event=None):
        if self.engine.task is None:
            self.engine.start(self._create_task)

    def _create_task(self, coroutine):
        return self.hass.async_create_background_task(coroutine, f"{DOMAIN}-{self.entry.entry_id}")

    @callback
    def physical_changed(self, event):
        old = event.data.get("old_state")
        new = event.data.get("new_state")
        old_value = percentage(old.state) if old else None
        new_value = percentage(new.state) if new else None
        if old_value is None and new_value is not None:
            self.engine.recovered()
        self.notify()

    @callback
    def remove_options_listener(self):
        if self.options_unsubscribe is not None:
            self.options_unsubscribe()
            self.options_unsubscribe = None

    async def close(self):
        for unsubscribe in self.unsubscribers:
            unsubscribe()
        await self.engine.stop()


async def async_setup_entry(hass, entry):
    """Load stored demand before creating the proxy entities."""
    store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
    saved = await store.async_load() or {}
    runtime = PulseRuntime(hass, entry, saved)
    entry.runtime_data = runtime
    registry = er.async_get(hass)
    for platform in ("sensor", "number"):
        for kind in ("opening", "closing"):
            old_entity_id = registry.async_get_entity_id(
                platform, DOMAIN, f"{entry.entry_id}_physical_{kind}"
            )
            if old_entity_id is not None:
                registry.async_remove(old_entity_id)
    runtime.unsubscribers.append(
        async_track_state_change_event(
            hass,
            [runtime.config[OPENING_ENTITY], runtime.config[CLOSING_ENTITY]],
            runtime.physical_changed,
        )
    )
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        await runtime.close()
        raise
    if hass.is_running:
        runtime.start()
    else:
        runtime.unsubscribers.append(
            hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, runtime.start)
        )
    runtime.options_unsubscribe = entry.add_update_listener(_options_updated)
    entry.async_on_unload(runtime.remove_options_listener)
    return True


async def _options_updated(hass, entry):
    config = entry.data | entry.options
    runtime = entry.runtime_data
    retargeted = any(
        runtime.config[key] != config[key] for key in (OPENING_ENTITY, CLOSING_ENTITY)
    )
    trv = discover_trvs(hass).get(configured_device_id(hass, config))
    if retargeted and trv:
        runtime.remove_options_listener()
        hass.config_entries.async_update_entry(entry, title=trv.name)
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass, entry):
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.close()
        return True
    return False


async def async_remove_entry(hass, entry):
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
