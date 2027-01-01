"""Collect a normalized payment export from Stripe and optional manual CSV."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from fleet_autopilot.paths import EXAMPLE_PAYMENTS
from fleet_autopilot.revenue.manual_csv import load_manual_csv
from fleet_autopilot.revenue.mapping import load_mapping, public_mapping
from fleet_autopilot.revenue.stripe_reader import StripeReader, charges_to_payments

PERIOD_START = "2027-01-01"


def load_export(path: str | Path) -> dict:
    data = json.loads(Path(path).read_text())
    if "payments" not in data or "coverage" not in data or "as_of" not in data:
        raise ValueError("Payment export must include as_of, coverage, and payments")
    return data


def collect_payments(
    as_of: str,
    mapping_path: str | Path | None = None,
    stripe_reader: StripeReader | None = None,
    manual_csv: str | Path | None = None,
    cashapp_complete: bool = False,
    input_export: str | Path | None = None,
) -> dict:
    """Build a payment export. Missing sources stay unverified; totals are never invented."""
    mapping = load_mapping(mapping_path)
    retrieved_at = datetime.now(timezone.utc).isoformat()
    if input_export:
        data = load_export(input_export)
        data.setdefault("retrieved_at", retrieved_at)
        return data

    payments: list[dict] = []
    coverage = {"stripe": False}
    notes = []

    reader = stripe_reader if stripe_reader is not None else StripeReader()
    if reader.available():
        account_id = reader.account_id()
        charges = reader.list_charges(PERIOD_START, as_of)
        sessions = reader.list_checkout_sessions(PERIOD_START, as_of)
        # Payment links are listed so operators can confirm the map still matches Stripe.
        reader.list_payment_links()
        payments.extend(charges_to_payments(charges, sessions, account_id))
        coverage["stripe"] = True
        known_accounts = {row["stripe_account_id"] for row in public_mapping(mapping).values()}
        if account_id not in known_accounts:
            notes.append(
                f"Stripe account {account_id} is not in the bot payment map; "
                "those charges stay unattributed until the map is updated."
            )
    else:
        notes.append("Stripe was not retrieved. Set STRIPE_API_KEY to a restricted read-only key.")

    if manual_csv:
        manual = load_manual_csv(manual_csv)
        payments.extend(manual)
        sources = {row["source"] for row in manual}
        for source in sorted(sources):
            if source == "stripe":
                continue
            if source not in coverage:
                coverage[source] = False
        if "cashapp" in sources or cashapp_complete:
            coverage["cashapp"] = bool(cashapp_complete)
            if not cashapp_complete:
                notes.append(
                    "Cash App CSV was loaded but coverage.cashapp is false until receipts are fully reviewed."
                )
        if "manual" in sources:
            coverage["manual"] = True
    else:
        notes.append("No manual CSV was provided. Cash App is excluded.")

    if not all(coverage.values()):
        notes.append("Unknown values are not zero.")

    return {
        "as_of": as_of,
        "retrieved_at": retrieved_at,
        "coverage": coverage,
        "coverage_note": " ".join(notes),
        "payments": payments,
        "example": False,
    }


def example_export() -> dict:
    return load_export(EXAMPLE_PAYMENTS)
