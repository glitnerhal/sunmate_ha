"""Opsætning i brugerfladen: API-token, valg af anlæg og genlogin."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_TOKEN
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import SunMateApi, SunMateAuthError, SunMateError, clean_token
from .const import CONF_ASSET_ID, DOMAIN

TOKEN_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_API_TOKEN): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        )
    }
)


def _asset_label(asset: dict[str, Any]) -> str:
    name = asset.get("name") or asset.get("asset_name") or asset.get("asset_type") or "Anlæg"
    return f"{name} ({str(asset['asset_id'])[:8]}…)"


class SunMateConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow for SunMate Cloud."""

    VERSION = 1

    def __init__(self) -> None:
        self._token: str | None = None
        self._assets: list[dict[str, Any]] = []

    async def _validate(self, token: str) -> tuple[list[dict[str, Any]], dict[str, str]]:
        """Find anlæg. Mangler tokenet assets:read, returneres fejlen 'need_asset_id'."""
        api = SunMateApi(async_get_clientsession(self.hass), token)
        try:
            assets = await api.async_get_assets()
        except SunMateAuthError:
            return [], {"base": "need_asset_id"}
        except SunMateError:
            return [], {"base": "cannot_connect"}
        if not assets:
            # Svaret havde ikke en form vi genkender: spørg om anlægs-id i stedet.
            return [], {"base": "need_asset_id"}
        return assets, {}

    async def _validate_asset(self, token: str, asset_id: str) -> dict[str, str]:
        """Tjek token direkte mod live-dashboardet for et kendt anlægs-id."""
        api = SunMateApi(async_get_clientsession(self.hass), token)
        try:
            await api.async_get_live(asset_id)
        except SunMateAuthError:
            return {"base": "invalid_auth"}
        except SunMateError:
            return {"base": "cannot_connect"}
        return {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            token = clean_token(user_input[CONF_API_TOKEN])
            assets, errors = await self._validate(token)
            if errors.get("base") == "need_asset_id":
                self._token = token
                return await self.async_step_asset_id()
            if not errors:
                self._token = token
                self._assets = assets
                if len(assets) == 1:
                    return await self._create(assets[0])
                return await self.async_step_asset()
        return self.async_show_form(step_id="user", data_schema=TOKEN_SCHEMA, errors=errors)

    async def async_step_asset(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            asset = next(
                a for a in self._assets if str(a["asset_id"]) == user_input[CONF_ASSET_ID]
            )
            return await self._create(asset)
        options = [
            {"value": str(a["asset_id"]), "label": _asset_label(a)} for a in self._assets
        ]
        return self.async_show_form(
            step_id="asset",
            data_schema=vol.Schema(
                {vol.Required(CONF_ASSET_ID): SelectSelector(SelectSelectorConfig(options=options))}
            ),
        )

    async def async_step_asset_id(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Tokenet må ikke liste anlæg: indtast anlægs-id selv."""
        errors: dict[str, str] = {}
        if user_input is not None:
            asset_id = user_input[CONF_ASSET_ID].strip()
            errors = await self._validate_asset(self._token, asset_id)
            if not errors:
                return await self._create({"asset_id": asset_id})
        return self.async_show_form(
            step_id="asset_id",
            data_schema=vol.Schema({vol.Required(CONF_ASSET_ID): str}),
            errors=errors,
        )

    async def _create(self, asset: dict[str, Any]) -> ConfigFlowResult:
        asset_id = str(asset["asset_id"])
        await self.async_set_unique_id(asset_id)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title="SunMate Cloud",
            data={CONF_API_TOKEN: self._token, CONF_ASSET_ID: asset_id},
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            token = clean_token(user_input[CONF_API_TOKEN])
            errors = await self._validate_asset(token, entry.data[CONF_ASSET_ID])
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_API_TOKEN: token}
                )
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=TOKEN_SCHEMA, errors=errors
        )
