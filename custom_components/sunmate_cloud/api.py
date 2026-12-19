"""Lille async-klient til SunMate Customer API v1."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout
from homeassistant.util.json import json_loads

from .const import API_BASE

TIMEOUT = ClientTimeout(total=20)
_LOGGER = logging.getLogger(__name__)


class SunMateError(Exception):
    """Generel fejl fra SunMate."""


class SunMateAuthError(SunMateError):
    """Token er ugyldigt, udløbet eller mangler rettigheder."""

    def __init__(self, message: str, status: int) -> None:
        super().__init__(message)
        self.status = status


def clean_token(token: str) -> str:
    """Fjern 'Bearer ', anførselstegn og mellemrum, som let følger med ved kopiering."""
    token = token.strip().strip("\"'").strip()
    if token.lower().startswith("bearer "):
        token = token[7:]
    return token.strip().strip("\"'").strip()


class SunMateRateLimitError(SunMateError):
    """For mange kald (HTTP 429)."""


class SunMateApi:
    """Klient til SunMate Customer API."""

    def __init__(self, session: ClientSession, token: str) -> None:
        self._session = session
        self._token = clean_token(token)

    async def _request(
        self, method: str, path: str, *, params: dict | None = None, json: Any = None
    ) -> Any:
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
        }
        try:
            async with self._session.request(
                method,
                f"{API_BASE}{path}",
                headers=headers,
                params=params,
                json=json,
                timeout=TIMEOUT,
            ) as resp:
                if resp.status in (401, 403):
                    _LOGGER.debug("SunMate svarede %s på %s: %s", resp.status, path, (await resp.text())[:200])
                    raise SunMateAuthError(f"HTTP {resp.status} på {path}", resp.status)
                if resp.status == 429:
                    raise SunMateRateLimitError("SunMate rate limit ramt")
                if resp.status >= 400:
                    text = (await resp.text())[:200]
                    raise SunMateError(f"HTTP {resp.status} på {path}: {text}")
                text = await resp.text()
                if not text.strip():
                    return None
                try:
                    return json_loads(text)
                except ValueError as err:
                    raise SunMateError(f"Ugyldig JSON fra {path}") from err
        except (ClientError, asyncio.TimeoutError) as err:
            raise SunMateError(f"Kunne ikke kontakte SunMate: {err}") from err

    async def async_get_assets(self) -> list[dict[str, Any]]:
        """Hent anlæg. Tåler at listen er pakket ind i 'assets' eller 'data'."""
        data = await self._request("GET", "/assets/list")
        _LOGGER.debug("SunMate assets/list: %s", str(data)[:1000])
        found: dict[str, dict[str, Any]] = {}

        def walk(node: Any, in_list: bool) -> None:
            if isinstance(node, list):
                for item in node:
                    walk(item, True)
            elif isinstance(node, dict):
                asset_id = node.get("asset_id") or node.get("assetId") or node.get("asset_uuid")
                if asset_id is None and in_list:
                    asset_id = node.get("id") or node.get("uuid")
                if isinstance(asset_id, (str, int)) and str(asset_id):
                    found.setdefault(str(asset_id), {**node, "asset_id": str(asset_id)})
                for value in node.values():
                    if isinstance(value, (list, dict)):
                        walk(value, in_list)

        walk(data, isinstance(data, list))
        return list(found.values())

    async def async_get_live(self, asset_id: str) -> dict[str, Any]:
        """Hent live-dashboard for ét anlæg."""
        data = await self._request(
            "GET", "/livedashboard", params={"asset_id": asset_id}
        )
        return self._unwrap(data, "livedashboard")

    @staticmethod
    def _unwrap(data: Any, what: str) -> dict[str, Any]:
        """SunMate svarer {"error": false, "data": {...}}. Pak det ud."""
        if isinstance(data, dict) and "error" in data and "data" in data:
            if data.get("error"):
                raise SunMateError(f"SunMate meldte fejl på {what}: {str(data)[:200]}")
            data = data["data"]
        if not isinstance(data, dict):
            raise SunMateError(f"Uventet svar fra {what}")
        return data

    async def async_get_notifications(self) -> dict[str, Any]:
        """Hent notifikationer."""
        data = await self._request("GET", "/notifications")
        try:
            return self._unwrap(data, "notifications")
        except SunMateError:
            if data is None:
                return {"unread_count": 0, "notifications": []}
            raise

    async def async_dismiss(self, ids: list[int | str]) -> None:
        """Afvis (marker som læst) notifikationer."""
        if ids:
            await self._request("POST", "/notifications/dismiss", json={"ids": ids})
