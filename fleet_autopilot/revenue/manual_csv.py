"""Load manual payment entries (Cash App and other off-Stripe sales) from CSV.

The committed example CSV is labeled EXAMPLE and contains no real payments.
"""
from __future__ import annotations

import csv
from pathlib import Path

TRUE = {"true", "1", "yes"}
FALSE = {"false", "0", "no"}
REQUIRED = (
    "source",
    "account",
    "payment_id",
    "paid_at",
    "amount_cents",
    "refunded_cents",
    "currency",
    "status",
    "test",
)


def _parse_bool(value: str, field: str, row_num: int) -> bool:
    text = (value or "").strip().lower()
    if text in TRUE:
        return True
    if text in FALSE:
        return False
    raise ValueError(f"CSV row {row_num}: {field} must be true or false")


def _parse_int(value: str, field: str, row_num: int) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise ValueError(f"CSV row {row_num}: {field} must be an integer") from exc


def load_manual_csv(path: str | Path) -> list[dict]:
    csv_path = Path(path)
    if not csv_path.exists():
        raise FileNotFoundError(f"Manual payments CSV not found: {csv_path}")
    payments = []
    with csv_path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Manual payments CSV is missing a header row")
        missing = [field for field in REQUIRED if field not in reader.fieldnames]
        if missing:
            raise ValueError(f"Manual payments CSV missing columns: {', '.join(missing)}")
        for index, row in enumerate(reader, start=2):
            if not any((value or "").strip() for value in row.values()):
                continue
            payment = {
                "source": (row.get("source") or "").strip(),
                "account": (row.get("account") or "").strip(),
                "payment_id": (row.get("payment_id") or "").strip(),
                "paid_at": (row.get("paid_at") or "").strip(),
                "amount_cents": _parse_int(row.get("amount_cents"), "amount_cents", index),
                "refunded_cents": _parse_int(row.get("refunded_cents"), "refunded_cents", index),
                "currency": (row.get("currency") or "").strip(),
                "status": (row.get("status") or "").strip(),
                "test": _parse_bool(row.get("test"), "test", index),
            }
            bot = (row.get("bot") or "").strip()
            if bot:
                payment["bot"] = bot
            link_id = (row.get("stripe_payment_link_id") or "").strip()
            if link_id:
                payment["stripe_payment_link_id"] = link_id
            product_id = (row.get("stripe_product_id") or "").strip()
            if product_id:
                payment["stripe_product_id"] = product_id
            economic_id = (row.get("economic_id") or "").strip()
            if economic_id:
                payment["economic_id"] = economic_id
            if payment["source"] == "cashapp":
                payment["business_sale"] = _parse_bool(
                    row.get("business_sale") or "", "business_sale", index
                )
                payment["evidence"] = (row.get("evidence") or "").strip()
            payments.append(payment)
    return payments
