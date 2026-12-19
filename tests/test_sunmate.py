"""Tests with responses shaped like the real SunMate Customer API v1 (fictional values)."""
import copy
from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryState, SOURCE_USER
from homeassistant.const import CONF_API_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.sunmate_cloud.const import API_BASE, DOMAIN, EVENT_NOTIFICATION

ASSET = "00000000-1111-4222-8333-444444444444"

def live(now=None):
    ts = (now or dt_util.now()).strftime("%d-%m-%Y %H:%M:%S")
    return {
        "status": "ok", "updated_at": ts,
        "site": {"ancillary_service": False, "ancillary_service_activated": False, "features": ["solar", "battery", "charger"]},
        "asset_info": {"asset_type": "inverter", "asset_id": ASSET, "last_update": ts, "status": "Normal",
            "settings": {"control_mode": "Load First", "solar_sell": True, "grid_charge": False, "battery_to_grid": False},
            "battery": {"power_w": 26, "soc_pct": 10, "charged_today_kwh": 0, "discharged_today_kwh": 0},
            "solar": {"power_w": 2, "produced_today_kwh": 0, "forecast_today_kwh": 3,
                      "strings": [{"id": "pv1", "power_w": 2}, {"id": "pv2", "power_w": 0}]},
            "grid": {"power_w": 402, "imported_today_kwh": 9.5, "exported_today_kwh": 0},
            "consumption": {"power_w": 321, "used_today_kwh": 9.4, "forecast_today_kwh": 22.09},
            "charger": {"power_kw": 0, "mode": "scheduled_price_charge", "phases": 3, "max_a": 16},
            "energy_mix": {"battery": {"kwh": 14, "pct": 63.64}, "grid": {"kwh": 6, "pct": 27.27}, "solar": {"kwh": 2, "pct": 9.09}}},
        "timeline": [{"hour": 1, "action": "use_battery"}],
        "pricing": {"currency": "DKK", "region": "DK1", "spot_price": "1.500",
                    "bands": {"low": "1.20", "medium": "1.80", "high": "2.70"}, "saved_today": 16},
        "economics": {"roi_today": 16, "roi_today_pct": 46.8, "roi_forecast": 35},
    }

NOTI = {"unread_count": 1, "notifications": [
    {"id": 11, "subject": "Test notification", "severity": 2},
    {"id": 12, "subject": "Permanent notice", "severity": 4}]}


def mock_api(aioclient_mock, live_data=None, noti=None):
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API_BASE}/assets/list", json=[{"asset_id": ASSET, "asset_type": "inverter"}])
    aioclient_mock.get(f"{API_BASE}/livedashboard", json={"error": False, "data": live_data or live()})
    aioclient_mock.get(f"{API_BASE}/notifications", json=noti or NOTI)
    aioclient_mock.post(f"{API_BASE}/notifications/dismiss", json={"dismissed": True})


async def setup(hass, aioclient_mock):
    mock_api(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ASSET, data={CONF_API_TOKEN: "abc", "asset_id": ASSET})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_config_flow(hass: HomeAssistant, aioclient_mock):
    mock_api(aioclient_mock)
    res = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    res = await hass.config_entries.flow.async_configure(res["flow_id"], {CONF_API_TOKEN: "Bearer abc"})
    assert res["type"] == "create_entry"
    assert res["data"] == {CONF_API_TOKEN: "abc", "asset_id": ASSET}
    assert aioclient_mock.mock_calls[0][3]["Authorization"] == "Bearer abc"



async def test_entities(hass, aioclient_mock):
    await setup(hass, aioclient_mock)
    s = hass.states
    assert s.get("sensor.sunmate_cloud_status").state == "Normal"
    assert s.get("sensor.sunmate_cloud_control_mode").state == "load_first"
    assert s.get("sensor.sunmate_cloud_charger_mode").state == "scheduled_price_charge"
    pl = s.get("sensor.sunmate_cloud_price_level")
    assert pl.state == "medium"
    spot = s.get("sensor.sunmate_cloud_spot_price")
    assert float(spot.state) == 1.5 and spot.attributes["unit_of_measurement"] == "DKK/kWh"
    assert spot.attributes["band_high"] == 2.7
    assert float(s.get("sensor.sunmate_cloud_saved_today").state) == 16
    assert float(s.get("sensor.sunmate_cloud_return_today_sunmate").state) == 46.8
    assert float(s.get("sensor.sunmate_cloud_energy_mix_battery").state) == 63.64
    assert s.get("binary_sensor.sunmate_cloud_solar_sell").state == "on"
    assert s.get("binary_sensor.sunmate_cloud_grid_charging").state == "off"
    assert s.get("binary_sensor.sunmate_cloud_inverter_connection").state == "on"
    assert s.get("sensor.sunmate_cloud_unread_notifications").state == "1"
    assert s.get("sensor.sunmate_cloud_latest_notification").state == "Test notification"
    assert int(s.get("sensor.sunmate_cloud_api_fields").state) > 40
    # Raw power sensors are disabled by default
    reg = er.async_get(hass)
    assert reg.async_get("sensor.sunmate_cloud_battery").disabled_by is not None
    assert s.get("sensor.sunmate_cloud_battery") is None


async def test_dismiss_skips_permanent(hass, aioclient_mock):
    await setup(hass, aioclient_mock)
    await hass.services.async_call("button", "press", {"entity_id": "button.sunmate_cloud_mark_notifications_as_read"}, blocking=True)
    posts = [c for c in aioclient_mock.mock_calls if c[0] == "POST"]
    assert posts[-1][2] == {"ids": [11]}
    res = await hass.services.async_call(DOMAIN, "dismiss_notifications", {"ids": [12]}, blocking=True, return_response=True)
    assert res == {"dismissed": [12]}


async def test_new_notification_fires_event(hass, aioclient_mock):
    await setup(hass, aioclient_mock)
    events = []
    hass.bus.async_listen(EVENT_NOTIFICATION, lambda e: events.append(e))
    noti = copy.deepcopy(NOTI)
    noti["notifications"].insert(0, {"id": 13, "subject": "Inverter offline", "description": "No data for 15 minutes", "severity": 3, "alert_type": "inverter"})
    mock_api(aioclient_mock, noti=noti)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=6))
    await hass.async_block_till_done()
    assert [e.data["subject"] for e in events] == ["Inverter offline"]
    ev = hass.states.get("event.sunmate_cloud_notification")
    assert ev.attributes["event_type"] == "notification"
    assert ev.attributes["subject"] == "Inverter offline"
    assert ev.attributes["description"] == "No data for 15 minutes"
    assert ev.attributes["alert_type"] == "inverter"
    assert events[0].data["description"] == "No data for 15 minutes"


async def test_new_api_field_detected(hass, aioclient_mock):
    await setup(hass, aioclient_mock)
    data = live()
    data["asset_info"]["charger"]["target_hours"] = 4
    mock_api(aioclient_mock, live_data=data)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=2))
    await hass.async_block_till_done()
    st = hass.states.get("sensor.sunmate_cloud_api_fields")
    assert "asset_info.charger.target_hours" in st.attributes["new_fields"]


async def test_stale_data_shows_disconnected(hass, aioclient_mock):
    await setup(hass, aioclient_mock)
    mock_api(aioclient_mock, live_data=live(dt_util.now() - timedelta(minutes=30)))
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=2))
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.sunmate_cloud_inverter_connection").state == "off"


async def test_auth_failure_starts_reauth(hass, aioclient_mock):
    entry = await setup(hass, aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API_BASE}/livedashboard", status=401)
    aioclient_mock.get(f"{API_BASE}/notifications", json=NOTI)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=2))
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress()
    assert any(f["context"]["source"] == "reauth" for f in flows)


async def test_unload(hass, aioclient_mock):
    entry = await setup(hass, aioclient_mock)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_config_flow_without_assets_scope(hass, aioclient_mock):
    aioclient_mock.get(f"{API_BASE}/assets/list", status=403)
    aioclient_mock.get(f"{API_BASE}/livedashboard", json=live())
    res = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    res = await hass.config_entries.flow.async_configure(res["flow_id"], {CONF_API_TOKEN: '"Bearer abc"'})
    assert res["step_id"] == "asset_id"
    res = await hass.config_entries.flow.async_configure(res["flow_id"], {"asset_id": ASSET})
    assert res["type"] == "create_entry"
    assert res["data"] == {CONF_API_TOKEN: "abc", "asset_id": ASSET}


async def test_config_flow_asset_id_bad_token(hass, aioclient_mock):
    aioclient_mock.get(f"{API_BASE}/assets/list", status=401)
    aioclient_mock.get(f"{API_BASE}/livedashboard", status=401)
    res = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    res = await hass.config_entries.flow.async_configure(res["flow_id"], {CONF_API_TOKEN: "x"})
    res = await hass.config_entries.flow.async_configure(res["flow_id"], {"asset_id": ASSET})
    assert res["errors"] == {"base": "invalid_auth"}


@pytest.mark.parametrize("payload", [
    {"data": {"assets": [{"asset_id": ASSET, "name": "Hjem"}]}},
    {"assets": [{"assetId": ASSET}]},
    [{"id": ASSET, "asset_type": "inverter"}],
    {"data": [{"asset": {"asset_id": ASSET}}]},
])
async def test_assets_shapes(hass, aioclient_mock, payload):
    aioclient_mock.get(f"{API_BASE}/assets/list", json=payload)
    res = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    res = await hass.config_entries.flow.async_configure(res["flow_id"], {CONF_API_TOKEN: "abc"})
    assert res["type"] == "create_entry" and res["data"]["asset_id"] == ASSET


async def test_unknown_assets_shape_asks_for_id(hass, aioclient_mock):
    aioclient_mock.get(f"{API_BASE}/assets/list", json={"count": 1})
    res = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    res = await hass.config_entries.flow.async_configure(res["flow_id"], {CONF_API_TOKEN: "abc"})
    assert res["step_id"] == "asset_id"


async def test_api_error_flag(hass, aioclient_mock):
    entry = await setup(hass, aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API_BASE}/livedashboard", json={"error": True, "data": None})
    aioclient_mock.get(f"{API_BASE}/notifications", json=NOTI)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=2))
    await hass.async_block_till_done()
    assert hass.states.get("sensor.sunmate_cloud_status").state == "unavailable"


async def test_retired_timeline_entity_removed(hass, aioclient_mock):
    mock_api(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ASSET, data={CONF_API_TOKEN: "abc", "asset_id": ASSET})
    entry.add_to_hass(hass)
    reg = er.async_get(hass)
    old = reg.async_get_or_create("sensor", DOMAIN, f"{ASSET}_timeline", config_entry=entry)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert reg.async_get(old.entity_id) is None
    assert reg.async_get_entity_id("sensor", DOMAIN, f"{ASSET}_status") is not None
