import json
from pathlib import Path

import pytest

from fleet_autopilot.paths import DEFAULT_MAP
from fleet_autopilot.revenue.mapping import load_mapping, public_mapping


@pytest.fixture
def mapping():
    return load_mapping(DEFAULT_MAP)


@pytest.fixture
def bots(mapping):
    return public_mapping(mapping)


@pytest.fixture
def captain_payment(bots):
    bot = bots["captain-doggbot"]
    return dict(
        source="stripe",
        account=bot["stripe_account_id"],
        payment_id="test_payment_1",
        stripe_payment_link_id=bot["stripe_payment_link_id"],
        amount_cents=1000,
        refunded_cents=200,
        currency="usd",
        paid_at="2027-01-01T08:00:00Z",
        status="paid",
        test=False,
    )


@pytest.fixture
def complete_export(captain_payment):
    def factory(payments):
        return dict(
            as_of="2027-01-01",
            retrieved_at="2027-01-02T08:00:00Z",
            coverage=dict(stripe=True),
            payments=payments,
        )

    return factory
