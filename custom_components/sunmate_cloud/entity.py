"""Fælles basisklasse."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)

from .const import DOMAIN, MANUFACTURER


def dig(data: Any, path: str) -> Any:
    """Hent værdi med punktum-sti, fx 'asset_info.battery.soc_pct'."""
    for key in path.split("."):
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


class SunMateEntity(CoordinatorEntity[DataUpdateCoordinator]):
    """Alle entiteter hører til én enhed: 'SunMate Cloud'."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: DataUpdateCoordinator, asset_id: str, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{asset_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, asset_id)},
            name="SunMate Cloud",
            manufacturer=MANUFACTURER,
            model="Customer API v1",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://portal.sunmate.io",
        )
