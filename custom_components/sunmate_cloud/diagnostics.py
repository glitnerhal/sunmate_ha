"""Diagnostik (Hent diagnostik i brugerfladen). Token og id'er skjules."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_TOKEN
from homeassistant.core import HomeAssistant

from .const import CONF_ASSET_ID
from .coordinator import SunMateConfigEntry

TO_REDACT = {CONF_API_TOKEN, CONF_ASSET_ID, "serial", "serial_number"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SunMateConfigEntry
) -> dict[str, Any]:
    """Returnér rå data fra SunMate til fejlsøgning."""
    data = entry.runtime_data
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "live_interval_s": data.live.update_interval.total_seconds()
        if data.live.update_interval
        else None,
        "new_fields": data.live.new_fields,
        "live": async_redact_data(data.live.data, TO_REDACT),
        "notifications": {
            "unread_count": data.notifications.data.unread_count,
            "items": data.notifications.data.items,
        },
    }
