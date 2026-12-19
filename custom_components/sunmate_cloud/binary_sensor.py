"""Binære sensorer for SunMate Cloud."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import STALE_AFTER
from .coordinator import SunMateConfigEntry, parse_sunmate_time
from .entity import SunMateEntity, dig


def _bool(path: str) -> Callable[[dict], bool | None]:
    def fn(d: dict) -> bool | None:
        value = dig(d, path)
        return None if value is None else bool(value)

    return fn


def _connected(d: dict) -> bool:
    updated = parse_sunmate_time(dig(d, "asset_info.last_update"))
    return updated is not None and dt_util.now() - updated < STALE_AFTER


@dataclass(frozen=True, kw_only=True)
class SunMateBinaryDescription(BinarySensorEntityDescription):
    """Beskriver én binær sensor."""

    value_fn: Callable[[dict[str, Any]], bool | None]


BINARY_SENSORS: tuple[SunMateBinaryDescription, ...] = (
    SunMateBinaryDescription(key="solar_sell", value_fn=_bool("asset_info.settings.solar_sell")),
    SunMateBinaryDescription(key="grid_charge", value_fn=_bool("asset_info.settings.grid_charge")),
    SunMateBinaryDescription(
        key="battery_to_grid", value_fn=_bool("asset_info.settings.battery_to_grid")
    ),
    SunMateBinaryDescription(key="ancillary_service", value_fn=_bool("site.ancillary_service")),
    SunMateBinaryDescription(
        key="ancillary_service_activated",
        value_fn=_bool("site.ancillary_service_activated"),
    ),
    SunMateBinaryDescription(
        key="inverter_connection",
        value_fn=_connected,
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SunMateConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Opret binære sensorer."""
    data = entry.runtime_data
    async_add_entities(
        SunMateBinarySensor(data.live, data.asset_id, desc) for desc in BINARY_SENSORS
    )


class SunMateBinarySensor(SunMateEntity, BinarySensorEntity):
    """Binær sensor baseret på live-data."""

    entity_description: SunMateBinaryDescription

    def __init__(self, coordinator, asset_id: str, description: SunMateBinaryDescription) -> None:
        super().__init__(coordinator, asset_id, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.value_fn(self.coordinator.data)
