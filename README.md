<img src="custom_components/sunmate_cloud/brand/logo@2x.png" alt="SunMate Cloud" width="300">

# SunMate Cloud for Home Assistant

Unofficial custom integration for the [SunMate.IO](https://sunmate.io) Customer API v1 (cloud). Not affiliated with SunMate.

*Dansk version længere nede.*

## Features

- **One shared API call** for all entities, polled every minute (every 20 s around the top of the hour, when SunMate switches between selling and charging). Well within SunMate's limit of 60 calls per minute.
- **UI setup** with an API token. If SunMate rejects the token, Home Assistant asks for a new one.
- **Sensors:** status, control mode, charger mode and power, spot price, price level (low/medium/high from SunMate's own bands), saved today, return today and forecast, solar and consumption forecast, energy mix, last update.
- **Binary sensors:** solar sell, grid charging, battery to grid, ancillary service, and inverter connection (off when SunMate's data is more than 10 minutes old).
- **Notifications:** unread count, latest notification, an event entity and the `sunmate_cloud_notification` event for every new notification.
- **Button and action** `sunmate_cloud.dismiss_notifications`. Permanent notifications are skipped.
- **API watch:** the *API fields* sensor lists new fields in its `new_fields` attribute when SunMate extends the API.
- **Diagnostics** with the raw data; token and IDs are redacted.

Battery, solar and grid power are disabled by default, as they are usually available locally. Enable them in Home Assistant if you want them.

## API token

Create it in the SunMate portal under *Integrations → Manage API Tokens* with these permissions: `assets:read`, `live_dashboard:read`, `notifications:read` and `notifications:dismiss`. Without `assets:read` you will be asked for your asset ID instead.

## Installation

Copy `custom_components/sunmate_cloud` to `/config/custom_components/`, restart Home Assistant and add **SunMate Cloud** under *Settings → Devices & services*.

---

## Dansk

Uofficiel integration til SunMate.IO Customer API v1. Den har ingen tilknytning til SunMate.

**Installation:** Kopiér `custom_components/sunmate_cloud` til `/config/custom_components/`, genstart Home Assistant og tilføj **SunMate Cloud** under *Indstillinger → Enheder og tjenester*.

**Token:** Lav det i SunMate-portalen under *Integrations → Manage API Tokens* med rettighederne `assets:read`, `live_dashboard:read`, `notifications:read` og `notifications:dismiss`.

Integrationen er oversat til dansk og engelsk.

## License

MIT
