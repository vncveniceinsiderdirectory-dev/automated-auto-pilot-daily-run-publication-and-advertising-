"""Webhook / Zapier adapter. Dry-run by default."""
from __future__ import annotations

import os

import requests

from fleet_autopilot.triggers.adapters.base import dry_run_result, live_enabled

TIMEOUT = 30


class WebhookAdapter:
    name = "webhook"

    def __init__(self, session: requests.Session | None = None, force_dry_run: bool = False):
        self.session = session or requests.Session()
        self.force_dry_run = force_dry_run

    def execute(self, action: dict) -> dict:
        if self.force_dry_run or not live_enabled():
            return dry_run_result(self.name, action)
        url = (action.get("payload") or {}).get("url") or os.environ.get("ZAPIER_WEBHOOK_URL", "")
        if not url:
            raise RuntimeError("Live webhooks require payload.url or ZAPIER_WEBHOOK_URL")
        response = self.session.post(url, json=action, timeout=TIMEOUT)
        if response.status_code >= 400:
            raise RuntimeError(f"Webhook POST failed with HTTP {response.status_code}")
        return {
            "adapter": self.name,
            "status": "sent",
            "acted": True,
            "action": action,
            "http_status": response.status_code,
        }
