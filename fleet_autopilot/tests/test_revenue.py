from pathlib import Path

from fleet_autopilot.revenue.collect import collect_payments
from fleet_autopilot.revenue.manual_csv import load_manual_csv
from fleet_autopilot.revenue.mapping import attribute_payment, load_mapping, public_mapping
from fleet_autopilot.revenue.stripe_reader import StripeReader, charges_to_payments
from fleet_autopilot.scoreboard.build import build


def test_mapping_has_33_unique_links(mapping, bots):
    assert len(bots) == 33
    links = {(row["stripe_account_id"], row["stripe_payment_link_id"]) for row in bots.values()}
    assert len(links) == 33


def test_attribute_by_payment_link(mapping, captain_payment):
    assert attribute_payment(captain_payment, mapping) == "captain-doggbot"
    unknown = dict(captain_payment, stripe_payment_link_id="plink_unknown")
    assert attribute_payment(unknown, mapping) == "unattributed"


def test_manual_csv_example_is_header_only():
    from fleet_autopilot.paths import EXAMPLE_MANUAL_CSV

    assert load_manual_csv(EXAMPLE_MANUAL_CSV) == []


def test_manual_csv_loads_cashapp(tmp_path):
    path = tmp_path / "manual.csv"
    path.write_text(
        "source,account,payment_id,paid_at,amount_cents,refunded_cents,currency,status,test,bot,business_sale,evidence\n"
        "cashapp,example_recipient,example-csv-1,2027-01-01T12:00:00-08:00,1500,0,usd,paid,false,,true,EXAMPLE synthetic CSV row for tests\n"
    )
    rows = load_manual_csv(path)
    assert len(rows) == 1
    assert rows[0]["source"] == "cashapp"
    assert rows[0]["amount_cents"] == 1500
    assert rows[0]["business_sale"] is True


def test_stripe_reader_is_get_only_and_paginates():
    calls = []

    def getter(path, params):
        calls.append((path, dict(params)))
        if path == "/account":
            return {"id": "acct_example"}
        if params.get("starting_after") == "ch_1":
            return {"data": [{"id": "ch_2"}], "has_more": False}
        return {"data": [{"id": "ch_1"}], "has_more": True}

    reader = StripeReader(api_key="rk_test_readonly", getter=getter)
    charges = reader.list_all("/charges")
    assert [item["id"] for item in charges] == ["ch_1", "ch_2"]
    assert all(path.startswith("/") for path, _ in calls)


def test_charges_to_payments_maps_checkout_link_and_drops_customer_fields():
    charges = [
        {
            "id": "ch_live_1",
            "amount": 2500,
            "amount_refunded": 0,
            "currency": "usd",
            "paid": True,
            "status": "succeeded",
            "created": 1798790400,
            "livemode": True,
            "payment_intent": "pi_1",
            "billing_details": {"email": "should-not-be-copied@example.com", "name": "Do Not Store"},
            "metadata": {},
        }
    ]
    sessions = [{"id": "cs_1", "payment_intent": "pi_1", "payment_link": "plink_abc"}]
    payments = charges_to_payments(charges, sessions, "acct_example")
    assert payments[0]["stripe_payment_link_id"] == "plink_abc"
    assert payments[0]["test"] is False
    blob = str(payments)
    assert "should-not-be-copied@example.com" not in blob
    assert "Do Not Store" not in blob


def test_collect_without_key_is_unverified(mapping):
    reader = StripeReader(api_key="")
    export = collect_payments("2027-01-01", stripe_reader=reader)
    assert export["coverage"]["stripe"] is False
    assert export["payments"] == []
    result = build(export, mapping)
    assert result["totals"]["gross_cents"] is None


def test_collect_with_mock_stripe_and_csv(tmp_path, mapping, bots):
    bot = bots["venice-social-poster"]

    class FakeReader:
        def available(self):
            return True

        def account_id(self):
            return bot["stripe_account_id"]

        def list_charges(self, start, end):
            return [
                {
                    "id": "ch_mock_1",
                    "amount": 1800,
                    "amount_refunded": 0,
                    "currency": "usd",
                    "paid": True,
                    "status": "succeeded",
                    "created": 1798790400,
                    "livemode": True,
                    "payment_intent": "pi_mock",
                    "metadata": {},
                }
            ]

        def list_checkout_sessions(self, start, end):
            return [
                {
                    "id": "cs_mock",
                    "payment_intent": "pi_mock",
                    "payment_link": bot["stripe_payment_link_id"],
                }
            ]

        def list_payment_links(self):
            return [{"id": bot["stripe_payment_link_id"]}]

    csv_path = tmp_path / "manual.csv"
    csv_path.write_text(
        "source,account,payment_id,paid_at,amount_cents,refunded_cents,currency,status,test,bot,business_sale,evidence\n"
        "cashapp,example_recipient,example-csv-2,2027-01-01T12:00:00-08:00,500,0,usd,paid,false,clip-desk,true,EXAMPLE synthetic CSV row for tests\n"
    )
    export = collect_payments(
        "2027-01-01",
        stripe_reader=FakeReader(),
        manual_csv=csv_path,
        cashapp_complete=True,
    )
    result = build(export, mapping)
    rows = {row["bot"]: row for row in result["bots"]}
    assert rows["venice-social-poster"]["gross_cents"] == 1800
    assert rows["clip-desk"]["gross_cents"] == 500
    assert result["complete"] is True
