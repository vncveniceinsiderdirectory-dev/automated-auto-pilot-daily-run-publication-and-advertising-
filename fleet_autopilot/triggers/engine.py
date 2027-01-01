"""Evaluate YAML trigger rules and queue adapter actions.

Default is dry-run. Live adapter calls happen only when FLEET_AUTOPILOT_LIVE is set
and the caller does not pass dry_run=True.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from fleet_autopilot.paths import DEFAULT_QUEUE_PATH, DEFAULT_TRIGGERS
from fleet_autopilot.triggers.adapters import ADAPTERS

TZ = ZoneInfo("America/Los_Angeles")


def load_rules(path: str | Path | None = None) -> dict:
    rules_path = Path(path) if path else DEFAULT_TRIGGERS
    data = yaml.safe_load(rules_path.read_text()) or {}
    rules = data.get("rules")
    if not isinstance(rules, list) or not rules:
        raise ValueError("triggers YAML must contain a non-empty rules list")
    for rule in rules:
        if not rule.get("id") or not rule.get("when") or not rule.get("then"):
            raise ValueError("each rule needs id, when, and then")
        adapter = (rule["then"] or {}).get("adapter")
        if adapter not in ADAPTERS:
            raise ValueError(f"Unknown adapter {adapter} in rule {rule.get('id')}")
    return data


def _today(as_of: str | None) -> date:
    if as_of:
        return date.fromisoformat(as_of)
    return datetime.now(TZ).date()


def _parse_day(value: str | None) -> date | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(TZ).date()


def _match_rule(rule: dict, context: dict, today: date) -> list[dict]:
    when = rule["when"]
    kind = when.get("type")
    matches = []
    if kind == "schedule":
        cadence = when.get("cadence", "daily")
        if cadence == "daily":
            matches.append({"reason": "daily schedule", "as_of": today.isoformat()})
        elif cadence == "weekly" and today.weekday() == int(when.get("weekday", 0)):
            matches.append({"reason": "weekly schedule", "as_of": today.isoformat()})
        else:
            return []
    elif kind == "outreach_no_reply":
        days = int(when.get("days", 3))
        for lead in context.get("leads") or []:
            if lead.get("replied"):
                continue
            outreach_day = _parse_day(lead.get("last_outreach_at"))
            if outreach_day is None:
                continue
            if today - outreach_day >= timedelta(days=days):
                matches.append(
                    {
                        "reason": f"no reply {days} days after outreach",
                        "lead_id": lead.get("id"),
                        "lead_label": lead.get("label"),
                    }
                )
    elif kind == "new_payment":
        seen = set(context.get("seen_payment_ids") or [])
        for payment in context.get("payments") or []:
            payment_id = payment.get("payment_id")
            if payment_id and payment_id not in seen:
                matches.append(
                    {
                        "reason": "new payment",
                        "payment_id": payment_id,
                        "bot": payment.get("bot"),
                        "source": payment.get("source"),
                    }
                )
    elif kind == "rescope_bot":
        for bot in context.get("rescope_bots") or []:
            matches.append({"reason": "$0 collected; review for re-scoping", "bot": bot})
    else:
        raise ValueError(f"Unknown trigger type: {kind}")
    return matches


def _queue_action(rule: dict, match: dict, today: date) -> dict:
    then = dict(rule["then"])
    payload = dict(then.get("payload") or {})
    payload["match"] = match
    return {
        "id": f"{rule['id']}:{match.get('payment_id') or match.get('lead_id') or match.get('bot') or today.isoformat()}",
        "rule_id": rule["id"],
        "adapter": then["adapter"],
        "action": then.get("action"),
        "payload": payload,
        "queued_at": datetime.now(timezone.utc).isoformat(),
        "as_of": today.isoformat(),
    }


def run_triggers(
    rules_path: str | Path | None = None,
    context: dict | None = None,
    as_of: str | None = None,
    dry_run: bool = True,
    queue_path: str | Path | None = None,
    adapters: dict | None = None,
) -> dict:
    rules_doc = load_rules(rules_path)
    today = _today(as_of)
    context = dict(context or {})
    queued = []
    for rule in rules_doc["rules"]:
        if rule.get("enabled", True) is False:
            continue
        for match in _match_rule(rule, context, today):
            queued.append(_queue_action(rule, match, today))

    results = []
    adapter_cache = {}
    force_dry_run = dry_run
    for action in queued:
        name = action["adapter"]
        if adapters and name in adapters:
            adapter = adapters[name]
        else:
            if name not in adapter_cache:
                adapter_cache[name] = ADAPTERS[name](force_dry_run=force_dry_run)
            adapter = adapter_cache[name]
        results.append(adapter.execute(action))

    output = {
        "as_of": today.isoformat(),
        "dry_run": force_dry_run,
        "queued": queued,
        "results": results,
        "acted": any(item.get("acted") for item in results),
    }
    path = Path(queue_path) if queue_path else DEFAULT_QUEUE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(output, indent=2) + "\n")
    output["queue_path"] = str(path)
    return output
