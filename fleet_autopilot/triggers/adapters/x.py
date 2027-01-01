"""X (Twitter) adapter. Dry-run by default. Tests never enable live sends."""
from __future__ import annotations

import os

import requests

from fleet_autopilot.triggers.adapters.base import dry_run_result, live_enabled

TIMEOUT = 30


class XAdapter:
    name = "x"

    def __init__(self, session: requests.Session | None = None, force_dry_run: bool = False):
        self.session = session or requests.Session()
        self.force_dry_run = force_dry_run

    def execute(self, action: dict) -> dict:
        if self.force_dry_run or not live_enabled():
            return dry_run_result(self.name, action)
        token = os.environ.get("X_BEARER_TOKEN", "")
        if not token:
            raise RuntimeError("Live X posts require X_BEARER_TOKEN")
        text = (action.get("payload") or {}).get("text")
        if not text:
            raise ValueError("X action payload.text is required")
        response = self.session.post(
            "https://api.x.com/2/tweets",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"text": text},
            timeout=TIMEOUT,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"X post failed with HTTP {response.status_code}")
        return {
            "adapter": self.name,
            "status": "sent",
            "acted": True,
            "action": action,
            "response_id": (response.json() or {}).get("data", {}).get("id"),
        }
