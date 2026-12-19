"""Coordinators: ét API-kald deles af alle entiteter."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import SunMateApi, SunMateAuthError, SunMateError, SunMateRateLimitError
from .const import (
    DOMAIN,
    EVENT_NOTIFICATION,
    FAST_MINUTES,
    LIVE_INTERVAL_FAST,
    LIVE_INTERVAL_NORMAL,
    NOTIFICATIONS_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

type SunMateConfigEntry = ConfigEntry[SunMateRuntimeData]


@dataclass
class SunMateRuntimeData:
    """Det der hører til én opsætning."""

    api: SunMateApi
    asset_id: str
    live: SunMateLiveCoordinator
    notifications: SunMateNotificationCoordinator


def field_paths(data: Any, prefix: str = "") -> set[str]:
    """Alle stier i et JSON-svar. Lister med objekter tælles som ét element."""
    paths: set[str] = set()
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            paths.add(path)
            paths |= field_paths(value, path)
    elif isinstance(data, list):
        for item in data[:1]:
            paths |= field_paths(item, f"{prefix}[]")
    return paths


def parse_sunmate_time(value: Any) -> datetime | None:
    """SunMate sender 'dd-mm-yyyy HH:MM:SS' i lokal tid, eller ISO 8601."""
    if not isinstance(value, str) or not value:
        return None
    parsed = dt_util.parse_datetime(value)
    if parsed is None:
        try:
            parsed = datetime.strptime(value, "%d-%m-%Y %H:%M:%S")
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_util.get_default_time_zone())
    return parsed


class SunMateLiveCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Henter live-dashboard. Hurtigere omkring timeskift."""

    config_entry: SunMateConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: SunMateConfigEntry, api: SunMateApi, asset_id: str
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} live",
            update_interval=LIVE_INTERVAL_NORMAL,
        )
        self.api = api
        self.asset_id = asset_id
        self.known_fields: set[str] | None = None
        self.new_fields: list[str] = []

    def _next_interval(self) -> None:
        # Næste hentning ligger op til 60 sek. ude, så vi kigger ét minut frem.
        minute = (dt_util.now().minute + 1) % 60
        fast = minute in FAST_MINUTES
        self.update_interval = LIVE_INTERVAL_FAST if fast else LIVE_INTERVAL_NORMAL

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            data = await self.api.async_get_live(self.asset_id)
        except SunMateAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except SunMateRateLimitError as err:
            self.update_interval = LIVE_INTERVAL_NORMAL * 2
            raise UpdateFailed(str(err)) from err
        except SunMateError as err:
            raise UpdateFailed(str(err)) from err

        self._next_interval()

        paths = field_paths(data)
        if self.known_fields is None:
            self.known_fields = paths
        else:
            added = sorted(paths - self.known_fields)
            if added:
                _LOGGER.info("SunMate sender nye felter: %s", ", ".join(added))
                self.new_fields = sorted(set(self.new_fields) | set(added))
                self.known_fields |= paths
        return data


@dataclass
class NotificationState:
    """Notifikationer plus hvilke id'er vi allerede har set."""

    unread_count: int = 0
    items: list[dict[str, Any]] = field(default_factory=list)


class SunMateNotificationCoordinator(DataUpdateCoordinator[NotificationState]):
    """Henter notifikationer og sender et event for hver ny."""

    config_entry: SunMateConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SunMateConfigEntry, api: SunMateApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} notifikationer",
            update_interval=NOTIFICATIONS_INTERVAL,
        )
        self.api = api
        self._seen: set[str] | None = None
        self._listeners_new: list[Callable[[dict[str, Any]], None]] = []

    @callback
    def async_add_new_listener(
        self, cb: Callable[[dict[str, Any]], None]
    ) -> Callable[[], None]:
        """Lyt efter nye notifikationer (bruges af event-entiteten)."""
        self._listeners_new.append(cb)

        def remove() -> None:
            self._listeners_new.remove(cb)

        return remove

    async def _async_update_data(self) -> NotificationState:
        try:
            raw = await self.api.async_get_notifications()
        except SunMateAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except SunMateError as err:
            raise UpdateFailed(str(err)) from err

        items = [n for n in raw.get("notifications") or [] if isinstance(n, dict)]
        ids = {str(n.get("id")) for n in items}
        if self._seen is None:
            # Første hentning efter opstart: ingen events for gamle notifikationer.
            self._seen = ids
        else:
            for item in items:
                if str(item.get("id")) not in self._seen:
                    self.hass.bus.async_fire(
                        EVENT_NOTIFICATION,
                        {
                            "config_entry_id": self.config_entry.entry_id,
                            "id": item.get("id"),
                            "subject": item.get("subject"),
                            "description": item.get("description") or item.get("message"),
                            "severity": item.get("severity"),
                            "alert_type": item.get("alert_type"),
                        },
                    )
                    for cb in list(self._listeners_new):
                        cb(item)
            self._seen = ids

        try:
            unread = int(raw.get("unread_count"))
        except (TypeError, ValueError):
            unread = len(items)
        return NotificationState(unread_count=unread, items=items)
