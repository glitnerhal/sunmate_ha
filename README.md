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

**HACS (recommended):** [![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=glitnerhal&repository=sunmate_ha&category=integration)
or add `https://github.com/glitnerhal/sunmate_ha` as a custom repository of type *Integration*. Restart Home Assistant and add **SunMate Cloud** under *Settings → Devices & services*.

**Manual:** copy `custom_components/sunmate_cloud` to `/config/custom_components/` and restart.

## Blueprint: SunMate notifications as push

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fglitnerhal%2Fsunmate_ha%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsunmate_cloud%2Fnotifikationer.yaml)

Sends new SunMate notifications to a phone with the Home Assistant app. Notifications that can be dismissed get a *Mark as read* button, which dismisses exactly that notification at SunMate and clears the push. The texts are in Danish and can be changed in the blueprint inputs.

## Example dashboard

[`examples/dashboard.yaml`](examples/dashboard.yaml) is a clean dashboard that only uses this integration's entities. Paste it into a new dashboard with the raw configuration editor. The entity IDs are the Danish defaults; if your entity IDs differ (another language, or the device is in an area), search and replace `sunmate_cloud_` with your prefix.

---

## Dansk

Uofficiel integration til SunMate.IO Customer API v1. Den har ingen tilknytning til SunMate.

**Installation:** Tilføj `https://github.com/glitnerhal/sunmate_ha` i HACS som brugerdefineret repository af typen *Integration* (eller brug knappen øverst), genstart Home Assistant og tilføj **SunMate Cloud** under *Indstillinger → Enheder og tjenester*. Uden HACS kan du kopiere `custom_components/sunmate_cloud` til `/config/custom_components/`.

**Token:** Lav det i SunMate-portalen under *Integrations → Manage API Tokens* med rettighederne `assets:read`, `live_dashboard:read`, `notifications:read` og `notifications:dismiss`.

**Beskeder som push:** [Importér blueprintet](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fglitnerhal%2Fsunmate_ha%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsunmate_cloud%2Fnotifikationer.yaml). Det sender SunMates beskeder til din telefon med knappen *Marker som læst*, som markerer netop den besked som læst hos SunMate.

**Eksempel-dashboard:** [`examples/dashboard.yaml`](examples/dashboard.yaml) bruger kun integrationens egne entiteter. Indsæt det i et nyt dashboard via den rå konfigurationseditor. Ligger SunMate Cloud-enheden i et område, starter dine entitets-id'er med områdets navn: søg-og-erstat `sunmate_cloud_` med fx `teknik_sunmate_cloud_`.

Integrationen er oversat til dansk og engelsk.

## License

MIT
