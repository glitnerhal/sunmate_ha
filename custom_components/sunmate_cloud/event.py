"""Event-entitet: affyres for hver ny SunMate-notifikation."""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import SEVERITY_PERMANENT
from .coordinator import SunMateConfigEntry
from .entity import SunMateEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SunMateConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Opret event-entiteten."""
    data = entry.runtime_data
    async_add_entities([SunMateNotificationEvent(data.notifications, data.asset_id, "notification")])


class SunMateNotificationEvent(SunMateEntity, EventEntity):
    """Ny notifikation fra SunMate."""

    _attr_event_types = ["notification"]

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.coordinator.async_add_new_listener(self._handle_new))

    @callback
    def _handle_new(self, item: dict[str, Any]) -> None:
        self._trigger_event(
            "notification",
            {
                "id": item.get("id"),
                "subject": item.get("subject"),
                "description": item.get("description") or item.get("message"),
                "severity": item.get("severity"),
                "alert_type": item.get("alert_type"),
                "permanent": item.get("severity") == SEVERITY_PERMANENT,
            },
        )
        self.async_write_ha_state()
