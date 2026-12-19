"""Blueprintet indlæses og kører med Home Assistants egen validering."""
import pathlib
import shutil
import sys
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

# mobile_app trækker kamera-støtte ind, som kræver et C-bibliotek, testene ikke bruger.
sys.modules.setdefault("turbojpeg", MagicMock())

pytest.importorskip("homeassistant.components.mobile_app.device_action")

BP = pathlib.Path(__file__).parents[1] / "blueprints/automation/sunmate_cloud/notifikationer.yaml"


async def test_notification_blueprint(hass):
    dst = pathlib.Path(hass.config.path("blueprints/automation/sunmate_cloud"))
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copy(BP, dst)
    entry = MockConfigEntry(domain="mobile_app", data={"webhook_id": "w1"})
    entry.add_to_hass(hass)
    dev = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("mobile_app", "w1")}
    )
    push = async_mock_service(hass, "notify", "mobile_app_tlf")
    dismiss = async_mock_service(hass, "sunmate_cloud", "dismiss_notifications")
    with (
        patch("homeassistant.components.mobile_app.device_action.webhook_id_from_device_id", return_value="w1"),
        patch("homeassistant.components.mobile_app.device_action.get_notify_service", return_value="mobile_app_tlf"),
    ):
        assert await async_setup_component(hass, "automation", {"automation": {
            "id": "t", "use_blueprint": {"path": "sunmate_cloud/notifikationer.yaml", "input": {"telefon": dev.id}}}})
        await hass.async_block_till_done()
        assert [s.state for s in hass.states.async_all("automation")] == ["on"]

        hass.bus.async_fire("sunmate_cloud_notification", {"id": 11, "subject": "Inverter", "description": "Fejl 42", "severity": 2})
        await hass.async_block_till_done()
        data = push[0].data
        assert data["title"] == "Inverter" and data["message"] == "Fejl 42"
        assert data["data"]["actions"] == [{"action": "SUNMATE_AFVIS_11", "title": "Marker som læst"}]

        hass.bus.async_fire("sunmate_cloud_notification", {"id": 12, "subject": "Permanent", "severity": 4})
        await hass.async_block_till_done()
        assert push[1].data["title"] == "Besked fra SunMate" and push[1].data["message"] == "Permanent"
        assert push[1].data["data"]["actions"] == []

        hass.bus.async_fire("mobile_app_notification_action", {"action": "SUNMATE_AFVIS_11"})
        await hass.async_block_till_done()
        assert dismiss[0].data == {"ids": [11]}
        assert push[2].data["message"] == "clear_notification" and push[2].data["data"]["tag"] == "sunmate_11"

        hass.bus.async_fire("mobile_app_notification_action", {"action": "NOGET_ANDET"})
        await hass.async_block_till_done()
        assert len(dismiss) == 1
