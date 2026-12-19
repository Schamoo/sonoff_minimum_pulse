"""Config flow for paired minimum movement pulse proxies."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector

from .const import (
    CLOSE_PULSE_ENABLED,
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


def available_trvs(hass, exclude=None):
    """Exclude valve pairs already managed by another entry."""
    claimed = set()
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.entry_id != exclude:
            config = entry.data | entry.options
            if OPENING_ENTITY in config and CLOSING_ENTITY in config:
                claimed.update((config[OPENING_ENTITY], config[CLOSING_ENTITY]))
    return {
        device_id: trv
        for device_id, trv in discover_trvs(hass).items()
        if not claimed.intersection((trv.opening, trv.closing))
    }


def schema(hass, defaults, exclude=None, *, required=True):
    trvs = available_trvs(hass, exclude)
    current = configured_device_id(hass, defaults)
    options = [
        {"value": device_id, "label": trv.name}
        for device_id, trv in sorted(
            trvs.items(), key=lambda item: (item[1].name.casefold(), item[0])
        )
    ]
    if current and current not in trvs:
        options.append({"value": current, "label": "Current TRV (not currently detected)"})
    key = vol.Required if required else vol.Optional
    fields = {
        key(DEVICE_ID, default=current or vol.UNDEFINED): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=options, mode=selector.SelectSelectorMode.DROPDOWN
            )
        ),
    }
    for key, maximum in (
        (MINIMUM_CHANGE_THRESHOLD, 100),
        (MOVEMENT_PULSE_DELAY, 300),
        (COALESCE_DELAY, 60),
    ):
        fields[vol.Required(key, default=defaults.get(key, DEFAULTS[key]))] = (
            selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0, max=maximum, step=1, mode=selector.NumberSelectorMode.BOX
                )
            )
        )
    fields[
        vol.Required(
            CLOSE_PULSE_ENABLED,
            default=defaults.get(CLOSE_PULSE_ENABLED, DEFAULTS[CLOSE_PULSE_ENABLED]),
        )
    ] = selector.BooleanSelector()
    return vol.Schema(fields)


def validate(hass, data, exclude=None):
    """Reject invalid, looped, or already-managed source pairs."""
    opening = data[OPENING_ENTITY]
    closing = data[CLOSING_ENTITY]
    if opening == closing:
        return "same_entity"
    registry = er.async_get(hass)
    for entity_id in (opening, closing):
        row = registry.async_get(entity_id)
        if row and row.platform == DOMAIN:
            return "proxy_entity"
        state = hass.states.get(entity_id)
        if not entity_id.startswith("number.") or state is None:
            return "invalid_entity"
        try:
            if float(state.attributes["min"]) > 0 or float(state.attributes["max"]) < 100:
                return "invalid_range"
        except (KeyError, TypeError, ValueError):
            return "invalid_range"
    selected = {opening, closing}
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.entry_id == exclude:
            continue
        configured = entry.data | entry.options
        if selected & {configured[OPENING_ENTITY], configured[CLOSING_ENTITY]}:
            return "already_configured"
    return None


def resolve_input(hass, user_input, entry=None):
    """Resolve the selected physical TRV into its opening/closing number pair."""
    current = (entry.data | entry.options) if entry else {}
    device_id = user_input.get(DEVICE_ID)
    current_device_id = configured_device_id(hass, current)
    if entry and (device_id is None or device_id == current_device_id):
        # Preserve the physical pair for existing entries, including during outages.
        resolved = user_input | {
            DEVICE_ID: current_device_id,
            OPENING_ENTITY: current[OPENING_ENTITY],
            CLOSING_ENTITY: current[CLOSING_ENTITY],
        }
        return resolved, None

    trv = discover_trvs(hass).get(device_id) if device_id else None
    if trv is None:
        return None, "invalid_trv"
    result = user_input | {
        DEVICE_ID: device_id,
        OPENING_ENTITY: trv.opening,
        CLOSING_ENTITY: trv.closing,
    }
    error = validate(hass, result, entry.entry_id if entry else None)
    return result, error


class MinimumPulseConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up a pair of source numbers and expose pulse proxies."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            resolved, error = resolve_input(self.hass, user_input)
            if error is None:
                return self.async_create_entry(
                    title=discover_trvs(self.hass)[resolved[DEVICE_ID]].name, data=resolved
                )
            errors["base"] = error
        return self.async_show_form(
            step_id="user", data_schema=schema(self.hass, user_input or {}), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return MinimumPulseOptionsFlow()


class MinimumPulseOptionsFlow(config_entries.OptionsFlow):
    """Edit selected numbers and pulse parameters."""

    async def async_step_init(self, user_input=None):
        errors = {}
        defaults = self.config_entry.data | self.config_entry.options
        if user_input is not None:
            resolved, error = resolve_input(self.hass, user_input, self.config_entry)
            if error is None:
                return self.async_create_entry(title="", data=resolved)
            errors["base"] = error
        return self.async_show_form(
            step_id="init",
            data_schema=schema(
                self.hass,
                defaults | (user_input or {}),
                self.config_entry.entry_id,
                required=False,
            ),
            errors=errors,
        )
