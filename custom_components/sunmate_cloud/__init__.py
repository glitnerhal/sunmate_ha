"""SunMate Cloud – Home Assistant-integration til SunMate.IO Customer API."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.const import CONF_API_TOKEN, Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import SunMateApi, SunMateError
from .const import (
    ATTR_CONFIG_ENTRY,
    ATTR_IDS,
    CONF_ASSET_ID,
    DOMAIN,
    SERVICE_DISMISS,
    SEVERITY_PERMANENT,
)
from .coordinator import (
    SunMateConfigEntry,
    SunMateLiveCoordinator,
    SunMateNotificationCoordinator,
    SunMateRuntimeData,
)

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.EVENT, Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# Nøgler for entiteter, der er fjernet. "timeline" (0.1.2) viste kun historiske målinger.
RETIRED_KEYS = ("timeline",)

DISMISS_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY): cv.string,
        vol.Optional(ATTR_IDS): vol.All(cv.ensure_list, [vol.Any(int, cv.string)]),
    }
)


async def async_dismiss(entry: SunMateConfigEntry, ids: list | None = None) -> list:
    """Afvis notifikationer. Uden ids: alle der ikke er permanente."""
    data = entry.runtime_data
    if ids is None:
        ids = [
            n["id"]
            for n in data.notifications.data.items
            if n.get("id") is not None and n.get("severity") != SEVERITY_PERMANENT
        ]
    if ids:
        try:
            await data.api.async_dismiss(ids)
        except SunMateError as err:
            raise HomeAssistantError(f"SunMate afviste kaldet: {err}") from err
        await data.notifications.async_request_refresh()
    return ids


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Registrér services."""

    async def handle_dismiss(call: ServiceCall) -> dict:
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if wanted := call.data.get(ATTR_CONFIG_ENTRY):
            entries = [e for e in entries if e.entry_id == wanted]
        if not entries:
            raise ServiceValidationError("Ingen indlæst SunMate Cloud-opsætning fundet")
        dismissed: list = []
        for entry in entries:
            dismissed += await async_dismiss(entry, call.data.get(ATTR_IDS))
        return {"dismissed": dismissed}

    hass.services.async_register(
        DOMAIN,
        SERVICE_DISMISS,
        handle_dismiss,
        schema=DISMISS_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: SunMateConfigEntry) -> bool:
    """Sæt én SunMate-konto/anlæg op."""
    api = SunMateApi(async_get_clientsession(hass), entry.data[CONF_API_TOKEN])
    asset_id = entry.data[CONF_ASSET_ID]

    live = SunMateLiveCoordinator(hass, entry, api, asset_id)
    notifications = SunMateNotificationCoordinator(hass, entry, api)
    await live.async_config_entry_first_refresh()
    await notifications.async_config_entry_first_refresh()

    entry.runtime_data = SunMateRuntimeData(
        api=api, asset_id=asset_id, live=live, notifications=notifications
    )
    _remove_retired_entities(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _remove_retired_entities(hass: HomeAssistant, entry: SunMateConfigEntry) -> None:
    """Fjern entiteter fra ældre versioner, som integrationen ikke længere laver."""
    registry = er.async_get(hass)
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if any(reg_entry.unique_id.endswith(f"_{key}") for key in RETIRED_KEYS):
            registry.async_remove(reg_entry.entity_id)


async def async_unload_entry(hass: HomeAssistant, entry: SunMateConfigEntry) -> bool:
    """Fjern opsætningen."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
