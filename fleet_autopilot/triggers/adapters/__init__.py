"""Pluggable outbound adapters. Dry-run unless FLEET_AUTOPILOT_LIVE is set."""

from fleet_autopilot.triggers.adapters.base import live_enabled
from fleet_autopilot.triggers.adapters.gmail import GmailAdapter
from fleet_autopilot.triggers.adapters.webhook import WebhookAdapter
from fleet_autopilot.triggers.adapters.x import XAdapter

ADAPTERS = {
    "x": XAdapter,
    "gmail": GmailAdapter,
    "webhook": WebhookAdapter,
    "zapier": WebhookAdapter,
}

__all__ = ["ADAPTERS", "GmailAdapter", "WebhookAdapter", "XAdapter", "live_enabled"]
