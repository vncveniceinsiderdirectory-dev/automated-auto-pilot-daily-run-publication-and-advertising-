"""Read-only Stripe client. GET only. Never writes charges or customers.

Uses STRIPE_API_KEY (restricted read key). Does not store customer personal data.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Callable
from urllib.parse import urlencode

import requests

API_BASE = "https://api.stripe.com/v1"
TIMEOUT = 30
PAGE_LIMIT = 100


class StripeReadError(RuntimeError):
    pass


def _unix(iso_or_date: str, end_of_day: bool = False) -> int:
    text = iso_or_date
    if len(text) == 10:
        text = f"{text}T23:59:59+00:00" if end_of_day else f"{text}T00:00:00+00:00"
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return int(parsed.timestamp())


class StripeReader:
    """Paginated GET client for charges, payment links, and checkout sessions."""

    def __init__(
        self,
        api_key: str | None = None,
        session: requests.Session | None = None,
        getter: Callable | None = None,
    ):
        self.api_key = api_key if api_key is not None else os.environ.get("STRIPE_API_KEY", "")
        self.session = session or requests.Session()
        self._getter = getter

    def available(self) -> bool:
        return bool(self.api_key)

    def _get(self, path: str, params: dict | None = None) -> dict:
        if not self.api_key:
            raise StripeReadError("Set STRIPE_API_KEY to a restricted read-only key")
        if self._getter:
            return self._getter(path, params or {})
        query = f"?{urlencode(params, doseq=True)}" if params else ""
        response = self.session.get(
            f"{API_BASE}{path}{query}",
            auth=(self.api_key, ""),
            timeout=TIMEOUT,
            headers={"Accept": "application/json"},
        )
        if response.status_code >= 400:
            raise StripeReadError(f"Stripe GET {path} failed with HTTP {response.status_code}")
        payload = response.json()
        if not isinstance(payload, dict):
            raise StripeReadError(f"Stripe GET {path} returned a non-object")
        return payload

    def list_all(self, path: str, params: dict | None = None) -> list[dict]:
        items = []
        query = dict(params or {})
        query["limit"] = PAGE_LIMIT
        starting_after = None
        while True:
            page_params = dict(query)
            if starting_after:
                page_params["starting_after"] = starting_after
            payload = self._get(path, page_params)
            data = payload.get("data")
            if not isinstance(data, list):
                raise StripeReadError(f"Stripe GET {path} did not return a list")
            items.extend(data)
            if not payload.get("has_more"):
                break
            if not data:
                raise StripeReadError(f"Stripe GET {path} pagination stalled")
            starting_after = data[-1]["id"]
        return items

    def list_charges(self, created_gte: str, created_lte: str) -> list[dict]:
        return self.list_all(
            "/charges",
            {
                "created[gte]": _unix(created_gte),
                "created[lte]": _unix(created_lte, end_of_day=True),
            },
        )

    def list_payment_links(self) -> list[dict]:
        return self.list_all("/payment_links")

    def list_checkout_sessions(self, created_gte: str, created_lte: str) -> list[dict]:
        return self.list_all(
            "/checkout/sessions",
            {
                "created[gte]": _unix(created_gte),
                "created[lte]": _unix(created_lte, end_of_day=True),
            },
        )

    def account_id(self) -> str:
        payload = self._get("/account")
        account_id = payload.get("id")
        if not account_id:
            raise StripeReadError("Stripe account response missing id")
        return account_id


def _payment_intent_id(value) -> str | None:
    if isinstance(value, dict):
        return value.get("id")
    if isinstance(value, str) and value:
        return value
    return None


def charges_to_payments(
    charges: list[dict],
    sessions: list[dict],
    account_id: str,
) -> list[dict]:
    """Normalize Stripe charges into scoreboard payment records.

    Checkout sessions supply the payment link. Customer names, emails, and
    addresses are dropped.
    """
    link_by_intent = {}
    product_by_intent = {}
    for session in sessions:
        intent = _payment_intent_id(session.get("payment_intent"))
        if not intent:
            continue
        link = session.get("payment_link")
        if isinstance(link, dict):
            link = link.get("id")
        if link:
            link_by_intent[intent] = link
        metadata = session.get("metadata") or {}
        product_id = metadata.get("product_id") or metadata.get("stripe_product_id")
        if product_id:
            product_by_intent[intent] = product_id

    payments = []
    for charge in charges:
        intent = _payment_intent_id(charge.get("payment_intent"))
        created = datetime.fromtimestamp(int(charge["created"]), tz=timezone.utc)
        paid = bool(charge.get("paid")) and charge.get("status") == "succeeded"
        refunded = int(charge.get("amount_refunded") or 0)
        amount = int(charge.get("amount") or 0)
        status = "paid" if paid else (charge.get("status") or "failed")
        if status == "succeeded":
            status = "paid"
        if status not in {"paid", "pending", "failed", "cancelled", "unpaid"}:
            status = "failed" if not paid else "paid"
        record = {
            "source": "stripe",
            "account": account_id,
            "payment_id": charge["id"],
            "amount_cents": amount,
            "refunded_cents": refunded,
            "currency": (charge.get("currency") or "").lower(),
            "paid_at": created.isoformat(),
            "status": "paid" if paid else status,
            "test": not bool(charge.get("livemode")),
        }
        if intent and intent in link_by_intent:
            record["stripe_payment_link_id"] = link_by_intent[intent]
        metadata = charge.get("metadata") or {}
        if metadata.get("bot"):
            record["bot"] = metadata["bot"]
        product_id = metadata.get("product_id") or (intent and product_by_intent.get(intent))
        if product_id:
            record["stripe_product_id"] = product_id
        payments.append(record)
    return payments
