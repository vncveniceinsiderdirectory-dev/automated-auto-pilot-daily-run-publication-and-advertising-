"""Gmail adapter. Dry-run by default. Live mode drafts via Gmail API only when flagged."""
from __future__ import annotations

import os

import requests

from fleet_autopilot.triggers.adapters.base import dry_run_result, live_enabled

TIMEOUT = 30


class GmailAdapter:
    name = "gmail"

    def __init__(self, session: requests.Session | None = None, force_dry_run: bool = False):
        self.session = session or requests.Session()
        self.force_dry_run = force_dry_run

    def execute(self, action: dict) -> dict:
        if self.force_dry_run or not live_enabled():
            return dry_run_result(self.name, action)
        token = os.environ.get("GMAIL_ACCESS_TOKEN", "")
        if not token:
            raise RuntimeError("Live Gmail actions require GMAIL_ACCESS_TOKEN")
        payload = action.get("payload") or {}
        raw = payload.get("raw")
        if not raw:
            raise ValueError("Gmail live actions require payload.raw (base64url RFC 2822 draft)")
        # Create a draft rather than sending, so a human still reviews outreach.
        response = self.session.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/drafts",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"message": {"raw": raw}},
            timeout=TIMEOUT,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Gmail draft failed with HTTP {response.status_code}")
        return {
            "adapter": self.name,
            "status": "drafted",
            "acted": True,
            "action": action,
            "response_id": (response.json() or {}).get("id"),
        }
