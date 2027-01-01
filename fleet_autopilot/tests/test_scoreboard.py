import copy
import json

from fleet_autopilot.paths import EXAMPLE_PAYMENTS
from fleet_autopilot.scoreboard.build import build
from fleet_autopilot.scoreboard.render import render


def test_example_seed_is_unverified_not_zero(mapping):
    result = build(json.loads(EXAMPLE_PAYMENTS.read_text()), mapping)
    assert result["example"] is True
    assert result["totals"]["gross_cents"] is None
    assert len(result["bots"]) == 33
    assert result["rescope_bots"] == []
    assert all(row["status"] == "Not verified" for row in result["bots"])


def test_accounting_and_unattributed(mapping, captain_payment, complete_export):
    old = dict(captain_payment, payment_id="old", paid_at="2026-12-31T23:59:59-08:00")
    other = dict(captain_payment, payment_id="other", stripe_payment_link_id=None)
    failed = dict(captain_payment, payment_id="failed", status="failed")
    test = dict(captain_payment, payment_id="test", test=True)
    result = build(
        complete_export([captain_payment, copy.deepcopy(captain_payment), old, other, failed, test]),
        mapping,
    )
    assert result["totals"]["gross_cents"] == 2000
    assert result["totals"]["net_after_refunds_cents"] == 1600
    assert result["totals"]["sales"] == 2
    rows = {row["bot"]: row for row in result["bots"]}
    assert rows["captain-doggbot"]["sales"] == 1
    assert rows["unattributed"]["sales"] == 1
    assert rows["clip-desk"]["sales"] == 0
    assert rows["clip-desk"]["status"] == "Re-scope: $0 collected"
    assert "clip-desk" in result["rescope_bots"]
    assert "captain-doggbot" not in result["rescope_bots"]


def test_incomplete_hides_totals(mapping, captain_payment, complete_export):
    data = complete_export([captain_payment])
    data["coverage"]["stripe"] = False
    result = build(data, mapping)
    assert result["totals"]["gross_cents"] is None
    assert result["rescope_bots"] == []


def test_conflicts(mapping, captain_payment, complete_export):
    try:
        build(complete_export([captain_payment, dict(captain_payment, amount_cents=1)]), mapping)
        raise AssertionError("expected conflict")
    except ValueError:
        pass
    try:
        build(complete_export([dict(captain_payment, bot="clip-desk")]), mapping)
        raise AssertionError("expected attribution conflict")
    except ValueError:
        pass


def test_cross_platform_duplicate(mapping, captain_payment, complete_export):
    first = dict(captain_payment, economic_id="same-sale")
    second = dict(captain_payment, source="printify", payment_id="print", economic_id="same-sale")
    data = complete_export([first, second])
    data["coverage"]["printify"] = True
    try:
        build(data, mapping)
        raise AssertionError("expected duplicate sale rejection")
    except ValueError:
        pass


def test_cashapp_sales(mapping, captain_payment, complete_export):
    cash = dict(
        source="cashapp",
        account="test_recipient",
        payment_id="gmail-test_1",
        amount_cents=10000,
        refunded_cents=1000,
        currency="usd",
        paid_at="2027-01-01T08:00:00Z",
        status="paid",
        test=False,
        business_sale=True,
        evidence="Synthetic test receipt for services",
    )
    pending = dict(cash, payment_id="pending", status="pending")
    data = complete_export([captain_payment, cash, copy.deepcopy(cash), pending])
    data["coverage"]["cashapp"] = True
    result = build(data, mapping)
    assert result["complete"] is True
    assert result["totals"]["gross_cents"] == 11000
    assert result["totals"]["net_after_refunds_cents"] == 9800
    rows = {row["bot"]: row for row in result["bots"]}
    assert rows["unattributed"]["gross_cents"] == 10000


def test_cashapp_requires_verified_business_sale(mapping, complete_export):
    cash = dict(
        source="cashapp",
        account="test_recipient",
        payment_id="gmail-test_1",
        amount_cents=10000,
        refunded_cents=0,
        currency="usd",
        paid_at="2027-01-01T08:00:00Z",
        status="paid",
        test=False,
        business_sale=True,
        evidence="Synthetic test receipt for services",
    )
    for change in [dict(business_sale=False), dict(business_sale=None), dict(evidence="")]:
        data = complete_export([dict(cash, **change)])
        data["coverage"]["cashapp"] = True
        try:
            build(data, mapping)
            raise AssertionError("expected cash app validation error")
        except ValueError:
            pass


def test_render_outputs_and_rescope_section(tmp_path, mapping, captain_payment, complete_export):
    result = build(complete_export([captain_payment]), mapping)
    render(result, tmp_path)
    markdown = (tmp_path / "scoreboard.md").read_text()
    assert (tmp_path / "scoreboard.json").exists()
    assert (tmp_path / "scoreboard.csv").exists()
    assert "Abbot Kinney" in markdown
    assert "Re-scope: $0 collected" in markdown
    assert "Abbott" not in markdown
    example = build(json.loads(EXAMPLE_PAYMENTS.read_text()), mapping)
    render(example, tmp_path)
    example_md = (tmp_path / "scoreboard.md").read_text()
    assert "EXAMPLE DATA ONLY" in example_md
    assert "Unknown values are not zero" in example_md
