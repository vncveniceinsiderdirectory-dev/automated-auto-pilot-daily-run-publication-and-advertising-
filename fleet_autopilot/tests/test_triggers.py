import json
from pathlib import Path

from fleet_autopilot.triggers.adapters.gmail import GmailAdapter
from fleet_autopilot.triggers.adapters.webhook import WebhookAdapter
from fleet_autopilot.triggers.adapters.x import XAdapter
from fleet_autopilot.triggers.engine import load_rules, run_triggers


class BoomSession:
    def post(self, *args, **kwargs):
        raise AssertionError("live HTTP send attempted during tests")


def test_rules_load():
    doc = load_rules()
    ids = {rule["id"] for rule in doc["rules"]}
    assert "daily-commercial-post" in ids
    assert "follow-up-no-reply" in ids
    assert "alert-on-new-payment" in ids
    text = json.dumps(doc)
    assert "Abbot Kinney" in text
    assert "Abbott" not in text


def test_triggers_queue_and_stay_dry_run(tmp_path, monkeypatch):
    monkeypatch.delenv("FLEET_AUTOPILOT_LIVE", raising=False)
    adapters = {
        "x": XAdapter(session=BoomSession(), force_dry_run=True),
        "gmail": GmailAdapter(session=BoomSession(), force_dry_run=True),
        "webhook": WebhookAdapter(session=BoomSession(), force_dry_run=True),
        "zapier": WebhookAdapter(session=BoomSession(), force_dry_run=True),
    }
    queue = tmp_path / "queued.json"
    result = run_triggers(
        context={
            "leads": [
                {
                    "id": "example-lead-1",
                    "label": "EXAMPLE lead — not a real person",
                    "last_outreach_at": "2026-12-28T10:00:00-08:00",
                    "replied": False,
                }
            ],
            "payments": [{"payment_id": "pay_example_1", "bot": "clip-desk", "source": "stripe"}],
            "seen_payment_ids": [],
            "rescope_bots": ["shopping-bot"],
        },
        as_of="2027-01-01",
        dry_run=True,
        queue_path=queue,
        adapters=adapters,
    )
    assert result["dry_run"] is True
    assert result["acted"] is False
    rule_ids = {item["rule_id"] for item in result["queued"]}
    assert "daily-commercial-post" in rule_ids
    assert "follow-up-no-reply" in rule_ids
    assert "alert-on-new-payment" in rule_ids
    assert "flag-zero-dollar-bots" in rule_ids
    saved = json.loads(queue.read_text())
    assert saved["acted"] is False
    assert all(item["status"] == "dry-run" for item in saved["results"])


def test_live_flag_still_dry_runs_when_cli_requests_dry_run(monkeypatch):
    monkeypatch.setenv("FLEET_AUTOPILOT_LIVE", "1")
    adapter = XAdapter(session=BoomSession(), force_dry_run=True)
    outcome = adapter.execute({"payload": {"text": "EXAMPLE"}})
    assert outcome["acted"] is False
    assert outcome["status"] == "dry-run"


def test_seen_payments_do_not_realert(tmp_path):
    result = run_triggers(
        context={
            "leads": [],
            "payments": [{"payment_id": "pay_example_1", "bot": "clip-desk", "source": "stripe"}],
            "seen_payment_ids": ["pay_example_1"],
            "rescope_bots": [],
        },
        as_of="2027-01-01",
        dry_run=True,
        queue_path=tmp_path / "queued.json",
    )
    assert all(item["rule_id"] != "alert-on-new-payment" for item in result["queued"])
