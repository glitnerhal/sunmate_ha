"""Konstanter for SunMate Cloud."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "sunmate_cloud"
MANUFACTURER: Final = "SunMate.IO"

API_BASE: Final = "https://portal.sunmate.io/api/customer/v1"

CONF_ASSET_ID: Final = "asset_id"

# SunMate tillader 60 kald i minuttet. Vi bruger højst 3-4.
LIVE_INTERVAL_NORMAL: Final = timedelta(seconds=60)
# Omkring timeskift skifter SunMate tilstand (salg/opladning), ofte 2-5 min. forsinket.
LIVE_INTERVAL_FAST: Final = timedelta(seconds=20)
FAST_MINUTES: Final = frozenset({59, 0, 1, 2, 3, 4, 5, 6})
NOTIFICATIONS_INTERVAL: Final = timedelta(minutes=5)

# Data ældre end dette regnes som at SunMate har mistet forbindelsen til inverteren.
STALE_AFTER: Final = timedelta(minutes=10)

# Notifikationer med denne severity er permanente og kan ikke afvises.
SEVERITY_PERMANENT: Final = 4

EVENT_NOTIFICATION: Final = f"{DOMAIN}_notification"
SERVICE_DISMISS: Final = "dismiss_notifications"
ATTR_IDS: Final = "ids"
ATTR_CONFIG_ENTRY: Final = "config_entry_id"
