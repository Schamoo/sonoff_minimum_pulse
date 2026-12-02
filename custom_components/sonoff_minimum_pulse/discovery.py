"""Discover compatible physical TRVs and their opening/closing number entities."""

import re
from dataclasses import dataclass

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import CLOSING_ENTITY, DEVICE_ID, DOMAIN, OPENING_ENTITY


@dataclass(frozen=True)
class Trv:
    """An unambiguous, enabled pair on one compatible physical device."""

    device_id: str
    name: str
    opening: str
    closing: str


def _is_trv(device):
    if device.disabled_by is not None:
        return False
    manufacturer = (device.manufacturer or "").casefold()
    model = (device.model or "").casefold()
    model_id = (device.model_id or "").casefold()
    return manufacturer in {"sonoff", "itead"} and (
        "trvzb" in model_id or "trvzb" in model or model == "zigbee thermostatic radiator valve"
    )


def _role(entity):
    """Match number entities by stable integration metadata."""
    for value in (entity.translation_key, entity.unique_id, entity.original_name, entity.entity_id):
        normalized = re.sub(r"[^a-z0-9]+", "_", (value or "").casefold())
        for role in ("opening", "closing"):
            if re.search(rf"(?:^|_)valve_{role}_degree(?:_|$)", normalized):
                return role
    return None


def discover_trvs(hass):
    """Only offer devices with exactly one enabled number for each travel role."""
    devices = dr.async_get(hass)
    registry = er.async_get(hass)
    pairs = {}
    for entity in registry.entities.values():
        if (
            entity.domain != "number"
            or entity.platform == DOMAIN
            or entity.disabled_by is not None
            or not entity.device_id
        ):
            continue
        role = _role(entity)
        if role is not None:
            pairs.setdefault(entity.device_id, {"opening": [], "closing": []})[role].append(
                entity.entity_id
            )
    result = {}
    for device_id, pair in pairs.items():
        device = devices.async_get(device_id)
        if device is None or not _is_trv(device) or any(len(pair[role]) != 1 for role in pair):
            continue
        result[device_id] = Trv(
            device_id,
            device.name_by_user or device.name or "Sonoff TRVZB",
            pair["opening"][0],
            pair["closing"][0],
        )
    return result


def configured_device_id(hass, config):
    """Infer the device for entries saved before device selection was added."""
    registry = er.async_get(hass)
    opening = registry.async_get(config.get(OPENING_ENTITY, ""))
    closing = registry.async_get(config.get(CLOSING_ENTITY, ""))
    if opening and closing and opening.device_id == closing.device_id:
        return opening.device_id
    return config.get(DEVICE_ID)
