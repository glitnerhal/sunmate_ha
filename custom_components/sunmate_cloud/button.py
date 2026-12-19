"""Knap: marker SunMate-notifikationer som læst."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import async_dismiss
from .coordinator import SunMateConfigEntry
from .entity import SunMateEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SunMateConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Opret knappen."""
    data = entry.runtime_data
    async_add_entities([SunMateDismissButton(data.notifications, data.asset_id, "dismiss_notifications")])


class SunMateDismissButton(SunMateEntity, ButtonEntity):
    """Afviser alle notifikationer, der ikke er permanente."""

    async def async_press(self) -> None:
        await async_dismiss(self.coordinator.config_entry)
