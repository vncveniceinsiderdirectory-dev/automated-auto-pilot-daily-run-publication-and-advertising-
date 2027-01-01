"""Shared adapter helpers. Live sends require FLEET_AUTOPILOT_LIVE=1."""
from __future__ import annotations

import os
from datetime import datetime, timezone


LIVE_VALUES = {"1", "true", "yes", "on"}


def live_enabled() -> bool:
    return os.environ.get("FLEET_AUTOPILOT_LIVE", "").strip().lower() in LIVE_VALUES


def dry_run_result(adapter: str, action: dict, reason: str = "dry-run") -> dict:
    return {
        "adapter": adapter,
        "status": "dry-run",
        "reason": reason,
        "acted": False,
        "action": action,
        "at": datetime.now(timezone.utc).isoformat(),
    }
