"""Load the bot-to-payment-link map and attribute payments to bots."""
from __future__ import annotations

import json
from pathlib import Path

from fleet_autopilot.paths import DEFAULT_MAP


def ident(value):
    if isinstance(value, dict):
        return value.get("id")
    return value


def load_mapping(path: str | Path | None = None) -> dict:
    mapping_path = Path(path) if path else DEFAULT_MAP
    mapping = json.loads(mapping_path.read_text())
    if not isinstance(mapping, dict) or not mapping:
        raise ValueError("bot payment map must be a non-empty object")
    links = {}
    products = {}
    for key, row in mapping.items():
        for field in ("bot_name", "stripe_payment_link_id", "stripe_account_id"):
            if not row.get(field):
                raise ValueError(f"Mapping for {key} is missing {field}")
        link_key = (row["stripe_account_id"], row["stripe_payment_link_id"])
        if link_key in links:
            raise ValueError("Two bots share a Stripe payment link")
        links[link_key] = key
        for product_id in row.get("stripe_product_ids") or []:
            product_key = (row["stripe_account_id"], product_id)
            if product_key in products and products[product_key] != key:
                raise ValueError("Two bots share a Stripe product")
            products[product_key] = key
    mapping["_links"] = links
    mapping["_products"] = products
    return mapping


def public_mapping(mapping: dict) -> dict:
    return {k: v for k, v in mapping.items() if not k.startswith("_")}


def attribute_payment(payment: dict, mapping: dict) -> str:
    """Return a bot key, or 'unattributed'. Never invents a bot."""
    bots = public_mapping(mapping)
    explicit = payment.get("bot")
    if explicit is not None and explicit not in bots:
        raise ValueError(f"Unknown bot: {explicit}")
    linked = None
    account = payment.get("account")
    if payment.get("source") == "stripe":
        link_id = ident(payment.get("stripe_payment_link_id"))
        if link_id:
            linked = mapping.get("_links", {}).get((account, link_id))
        if linked is None:
            product_id = ident(payment.get("stripe_product_id"))
            if product_id:
                linked = mapping.get("_products", {}).get((account, product_id))
    if explicit and linked and explicit != linked:
        raise ValueError(
            f"Conflicting bot attribution: {(payment.get('source'), account, payment.get('payment_id'))}"
        )
    return linked or explicit or "unattributed"
