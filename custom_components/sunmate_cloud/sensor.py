"""Sensorer for SunMate Cloud."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import slugify

from .coordinator import SunMateConfigEntry, field_paths, parse_sunmate_time
from .entity import SunMateEntity, dig

PRICE_LEVELS = ["low", "medium", "high"]


def _float(value: Any) -> float | None:
    try:
        return round(float(value), 4)
    except (TypeError, ValueError):
        return None


def _slug(value: Any) -> str | None:
    return slugify(str(value)) if value not in (None, "") else None


def _price_level(data: dict) -> str | None:
    spot = _float(dig(data, "pricing.spot_price"))
    low = _float(dig(data, "pricing.bands.low"))
    medium = _float(dig(data, "pricing.bands.medium"))
    if spot is None or low is None or medium is None:
        return None
    if spot <= low:
        return "low"
    if spot <= medium:
        return "medium"
    return "high"


@dataclass(frozen=True, kw_only=True)
class SunMateSensorDescription(SensorEntityDescription):
    """Beskriver én sensor ud fra live-data."""

    value_fn: Callable[[dict[str, Any]], Any]
    attr_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None
    currency_unit: bool = False


def _path(path: str, conv: Callable[[Any], Any] = _float) -> Callable[[dict], Any]:
    return lambda d: conv(dig(d, path))


# Raw power/battery values are usually available locally (e.g. Solarman or the
# SunMate Pulse), so these are disabled by default and can be enabled in HA.
LIVE_SENSORS: tuple[SunMateSensorDescription, ...] = (
    SunMateSensorDescription(
        key="status", value_fn=_path("asset_info.status", lambda v: v)
    ),
    SunMateSensorDescription(
        key="control_mode", value_fn=_path("asset_info.settings.control_mode", _slug)
    ),
    SunMateSensorDescription(
        key="charger_mode", value_fn=_path("asset_info.charger.mode", _slug)
    ),
    SunMateSensorDescription(
        key="charger_power",
        value_fn=_path("asset_info.charger.power_kw"),
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SunMateSensorDescription(
        key="charger_max_current",
        value_fn=_path("asset_info.charger.max_a"),
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        attr_fn=lambda d: {"phases": dig(d, "asset_info.charger.phases")},
    ),
    SunMateSensorDescription(
        key="battery_soc",
        value_fn=_path("asset_info.battery.soc_pct"),
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
    ),
    SunMateSensorDescription(
        key="battery_power",
        value_fn=_path("asset_info.battery.power_w"),
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
    ),
    SunMateSensorDescription(
        key="solar_power",
        value_fn=_path("asset_info.solar.power_w"),
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
    ),
    SunMateSensorDescription(
        key="grid_power",
        value_fn=_path("asset_info.grid.power_w"),
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
    ),
    SunMateSensorDescription(
        key="solar_forecast_today",
        value_fn=_path("asset_info.solar.forecast_today_kwh"),
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    SunMateSensorDescription(
        key="consumption_forecast_today",
        value_fn=_path("asset_info.consumption.forecast_today_kwh"),
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    SunMateSensorDescription(
        key="spot_price",
        value_fn=_path("pricing.spot_price"),
        currency_unit=True,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        attr_fn=lambda d: {
            "region": dig(d, "pricing.region"),
            "band_low": _float(dig(d, "pricing.bands.low")),
            "band_medium": _float(dig(d, "pricing.bands.medium")),
            "band_high": _float(dig(d, "pricing.bands.high")),
        },
    ),
    SunMateSensorDescription(
        key="price_level",
        value_fn=_price_level,
        device_class=SensorDeviceClass.ENUM,
        options=PRICE_LEVELS,
    ),
    SunMateSensorDescription(
        key="saved_today",
        value_fn=_path("pricing.saved_today"),
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="DKK",
    ),
    SunMateSensorDescription(
        key="roi_today",
        value_fn=_path("economics.roi_today"),
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="DKK",
    ),
    SunMateSensorDescription(
        key="roi_today_pct",
        value_fn=_path("economics.roi_today_pct"),
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
    ),
    SunMateSensorDescription(
        key="roi_forecast",
        value_fn=_path("economics.roi_forecast"),
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="DKK",
    ),
    *(
        SunMateSensorDescription(
            key=f"energy_mix_{src}",
            value_fn=_path(f"asset_info.energy_mix.{src}.pct"),
            native_unit_of_measurement=PERCENTAGE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,
            attr_fn=lambda d, src=src: {"kwh": dig(d, f"asset_info.energy_mix.{src}.kwh")},
        )
        for src in ("solar", "battery", "grid")
    ),
    SunMateSensorDescription(
        key="last_update",
        value_fn=_path("asset_info.last_update", parse_sunmate_time),
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SunMateConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Opret sensorer."""
    data = entry.runtime_data
    entities: list[SensorEntity] = [
        SunMateLiveSensor(data.live, data.asset_id, desc) for desc in LIVE_SENSORS
    ]
    entities += [
        SunMateApiFieldsSensor(data.live, data.asset_id, "api_fields"),
        SunMateUnreadSensor(data.notifications, data.asset_id, "notifications_unread"),
        SunMateLatestNotificationSensor(data.notifications, data.asset_id, "latest_notification"),
    ]
    async_add_entities(entities)


class SunMateLiveSensor(SunMateEntity, SensorEntity):
    """Sensor baseret på live-dashboardet."""

    entity_description: SunMateSensorDescription

    def __init__(self, coordinator, asset_id: str, description: SunMateSensorDescription) -> None:
        super().__init__(coordinator, asset_id, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def native_unit_of_measurement(self) -> str | None:
        if self.entity_description.currency_unit:
            currency = dig(self.coordinator.data, "pricing.currency") or "DKK"
            return f"{currency}/kWh"
        return self.entity_description.native_unit_of_measurement

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attr_fn is None:
            return None
        return self.entity_description.attr_fn(self.coordinator.data)


class SunMateApiFieldsSensor(SunMateEntity, SensorEntity):
    """Antal felter i live-data. Stiger tallet, har SunMate udvidet API'et."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int:
        return len(field_paths(self.coordinator.data))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"new_fields": self.coordinator.new_fields}


def _notification_summary(n: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": n.get("id"),
        "subject": n.get("subject"),
        "severity": n.get("severity"),
        "alert_type": n.get("alert_type"),
        "created": n.get("created_at") or n.get("created"),
    }


class SunMateUnreadSensor(SunMateEntity, SensorEntity):
    """Antal ulæste notifikationer."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int:
        return self.coordinator.data.unread_count

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"notifications": [_notification_summary(n) for n in self.coordinator.data.items]}


class SunMateLatestNotificationSensor(SunMateEntity, SensorEntity):
    """Overskriften på den nyeste notifikation."""

    @property
    def native_value(self) -> str | None:
        items = self.coordinator.data.items
        if not items:
            return None
        return str(items[0].get("subject") or "")[:255]

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        items = self.coordinator.data.items
        if not items:
            return None
        n = items[0]
        return {**_notification_summary(n), "description": n.get("description") or n.get("message")}
