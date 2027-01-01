"""Build the 2027 per-bot revenue scoreboard from a normalized payment export.

Adapted from the live Daily Revenue Tracker logic in the 2027 scoreboard handoff.
Read-only with respect to payment services. No network access.
"""
from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from fleet_autopilot.revenue.mapping import ident, public_mapping

TZ = ZoneInfo("America/Los_Angeles")
START, END = date(2027, 1, 1), date(2027, 12, 31)
# This package collects Stripe plus optional manual/Cash App entries.
# Shopify, Printify, and Gumroad remain accepted when a full export declares them.
REQUIRED_SOURCES = {"stripe"}
OPTIONAL_SOURCES = {"shopify", "printify", "gumroad", "cashapp", "manual"}
ALL_SOURCES = REQUIRED_SOURCES | OPTIONAL_SOURCES


def build(data, mapping):
    as_of = date.fromisoformat(data["as_of"])
    cov = data["coverage"]
    if not REQUIRED_SOURCES <= set(cov) or not set(cov) <= ALL_SOURCES or any(type(v) is not bool for v in cov.values()):
        raise ValueError(
            "coverage must declare true or false for stripe, and optionally "
            "shopify, printify, gumroad, cashapp, and manual"
        )
    if as_of >= START and any(cov.values()):
        if not data.get("retrieved_at"):
            raise ValueError("Complete snapshots require retrieved_at")
    complete = all(cov.values()) and as_of >= START
    bots = public_mapping(mapping)
    links = {(v["stripe_account_id"], v["stripe_payment_link_id"]): k for k, v in bots.items()}
    if len(links) != len(bots):
        raise ValueError("Two bots share a Stripe payment link")
    products = {}
    for key, row in bots.items():
        for product_id in row.get("stripe_product_ids") or []:
            product_key = (row["stripe_account_id"], product_id)
            if product_key in products and products[product_key] != key:
                raise ValueError("Two bots share a Stripe product")
            products[product_key] = key
    rows = {
        k: dict(
            bot=k,
            bot_name=v["bot_name"],
            gross_cents=0,
            refunded_cents=0,
            sales=0,
            daily_gross_cents=0,
            daily_sales=0,
            last=None,
        )
        for k, v in bots.items()
    }
    rows["unattributed"] = dict(
        bot="unattributed",
        bot_name="Unattributed sales",
        gross_cents=0,
        refunded_cents=0,
        sales=0,
        daily_gross_cents=0,
        daily_sales=0,
        last=None,
    )
    seen = {}
    seen_links = {}
    excluded = {"outside_period_or_after_report": 0, "not_paid": 0, "test": 0, "duplicates": 0}
    ledger = []
    for payment in data["payments"]:
        src = payment["source"]
        if src not in ALL_SOURCES:
            raise ValueError(f"Unsupported source: {src}")
        if src in OPTIONAL_SOURCES and src not in cov:
            raise ValueError(f"coverage must declare {src} when payments from {src} are included")
        for field in ("account", "payment_id"):
            if not isinstance(payment.get(field), str) or not payment[field]:
                raise ValueError(f"Payment missing {field}")
        key = (src, payment["account"], payment["payment_id"])
        if key in seen:
            if seen[key] != payment:
                raise ValueError(f"Conflicting duplicate payment: {key}")
            excluded["duplicates"] += 1
            continue
        seen[key] = payment
        if payment.get("test") is not False:
            if payment.get("test") is True:
                excluded["test"] += 1
                continue
            raise ValueError(f"Payment must explicitly state whether it is a test: {key}")
        if payment["status"] not in {"paid", "pending", "failed", "cancelled", "unpaid"}:
            raise ValueError(f"Unknown payment status: {payment['status']}")
        if payment["status"] != "paid":
            excluded["not_paid"] += 1
            continue
        eco = payment.get("economic_id")
        if eco:
            if eco in seen_links:
                raise ValueError(
                    f"Two records represent the same sale ({eco}); keep only the record that collected the money"
                )
            seen_links[eco] = key
        paid = datetime.fromisoformat(payment["paid_at"].replace("Z", "+00:00"))
        if paid.tzinfo is None:
            raise ValueError(f"paid_at needs a timezone: {key}")
        paid = paid.astimezone(TZ)
        day = paid.date()
        if not (START <= day <= END and day <= as_of):
            excluded["outside_period_or_after_report"] += 1
            continue
        if src == "cashapp":
            if payment.get("business_sale") is not True:
                raise ValueError(f"Cash App payment must be a confirmed business sale: {key}")
            if not isinstance(payment.get("evidence"), str) or not payment["evidence"].strip():
                raise ValueError(f"Cash App payment needs evidence from the original receipt: {key}")
        amount, refund = payment["amount_cents"], payment["refunded_cents"]
        if type(amount) is not int or type(refund) is not int or amount < 0 or not 0 <= refund <= amount:
            raise ValueError(f"Invalid amount or refund: {key}")
        if payment["currency"].lower() != "usd":
            raise ValueError(f"Non-USD payment cannot be combined with USD: {key}")
        explicit = payment.get("bot")
        linked = None
        if src == "stripe" and payment.get("stripe_payment_link_id"):
            linked = links.get((payment["account"], ident(payment["stripe_payment_link_id"])))
        if linked is None and src == "stripe" and payment.get("stripe_product_id"):
            linked = products.get((payment["account"], ident(payment["stripe_product_id"])))
        if explicit is not None and explicit not in bots:
            raise ValueError(f"Unknown bot: {explicit}")
        if explicit and linked and explicit != linked:
            raise ValueError(f"Conflicting bot attribution: {key}")
        bot = linked or explicit or "unattributed"
        row = rows[bot]
        row["gross_cents"] += amount
        row["refunded_cents"] += refund
        row["sales"] += 1
        if day == as_of:
            row["daily_gross_cents"] += amount
            row["daily_sales"] += 1
        if row["last"] is None or paid > row["last"]:
            row["last"] = paid
        ledger.append(
            {
                "source": src,
                "account": payment["account"],
                "payment_id": payment["payment_id"],
                "bot": bot,
                "paid_at": paid.isoformat(),
                "amount_cents": amount,
                "refunded_cents": refund,
            }
        )

    out = []
    rescope = []
    for key, row in rows.items():
        if key == "unattributed" and row["sales"] == 0:
            continue
        last = row.pop("last")
        row["last_payment_date"] = last.date().isoformat() if last else None
        row["net_after_refunds_cents"] = row["gross_cents"] - row["refunded_cents"]
        row["rescope"] = False
        if not complete:
            for field in (
                "gross_cents",
                "refunded_cents",
                "sales",
                "daily_gross_cents",
                "daily_sales",
                "last_payment_date",
                "net_after_refunds_cents",
            ):
                row[field] = None
            row["status"] = "Not verified" if as_of >= START else "Prepared before January 1"
        elif key == "unattributed":
            row["status"] = "Needs attribution"
        elif row["net_after_refunds_cents"] == 0:
            row["status"] = "Re-scope: $0 collected"
            row["rescope"] = True
            rescope.append(key)
        else:
            row["status"] = "Sales recorded"
        if key in bots:
            row["stripe_payment_link_id"] = bots[key]["stripe_payment_link_id"]
            row["stripe_checkout_url"] = bots[key].get("stripe_checkout_url")
            row["funnel_url"] = bots[key].get("funnel_url")
        out.append(row)
    totals = {}
    for field in (
        "gross_cents",
        "refunded_cents",
        "net_after_refunds_cents",
        "sales",
        "daily_gross_cents",
        "daily_sales",
    ):
        totals[field] = sum(row[field] for row in out) if complete else None
    return {
        "as_of": as_of.isoformat(),
        "timezone": "America/Los_Angeles",
        "period_start": START.isoformat(),
        "period_end": END.isoformat(),
        "complete": complete,
        "coverage": cov,
        "coverage_note": data.get("coverage_note", ""),
        "retrieved_at": data.get("retrieved_at"),
        "example": bool(data.get("example")),
        "totals": totals,
        "bots": out,
        "ledger": ledger,
        "excluded": excluded,
        "rescope_bots": rescope if complete else [],
    }
