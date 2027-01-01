# Fleet autopilot

Self-contained autopilot for Marcel Johnson's bot fleet at **Venetian Threads LLC**, Venice, CA 90291 (Abbot Kinney corridor).

This package lives in `fleet_autopilot/` and does not replace the existing Shopify/Pinterest daily run in `src/`.

This repository is public. Do not commit secrets, customer personal data, or live revenue figures. Seed files in `config/` are labeled **EXAMPLE** and contain no real payments.

## What it does

1. **revenue/** — Read-only Stripe collection (`charges`, `payment_links`, `checkout/sessions`) using a restricted `STRIPE_API_KEY`. Maps each payment link or product to a bot through `config/bot-payment-map.json`. Manual entries such as Cash App come from a CSV.
2. **scoreboard/** — Daily per-bot totals: collected amount, last payment date, sales count. Writes Markdown, CSV, and JSON. Flags verified `$0` bots for re-scoping. Unverified sources stay unknown; unknown is never treated as zero.
3. **triggers/** — YAML rules for a daily commercial post, follow-up N days after outreach with no reply, and alerts on new payments. Actions are queued as JSON and sent through X, Gmail, and webhook/Zapier adapters. Adapters are **dry-run by default**.
4. **brain/** — Shared knowledge store (facts, decisions, leads, revenue events) with provenance. Default backend is local SQLite plus markdown. The `BrainStore` interface can later swap to Basic Memory or Graphiti; those services are not bundled.
5. **cli.py** — `scoreboard`, `run-triggers --dry-run`, `brain add`, `brain search`.

The scoreboard accounting rules are adapted from the live 2027 Daily Revenue Tracker: paid USD sales only, refunds deducted, duplicates rejected, Cash App rows require a confirmed business sale and receipt evidence, and incomplete coverage hides totals.

## Setup

```bash
python3 -m pip install -r fleet_autopilot/requirements.txt
cp .env.example .env   # fill in values locally; never commit .env
```

Environment variables:

| Variable | Purpose |
| --- | --- |
| `STRIPE_API_KEY` | Restricted **read-only** Stripe key. Needs read access to Charges, Payment Links, Checkout Sessions, and Account. |
| `FLEET_AUTOPILOT_LIVE` | Set to `1` only when you intend adapters to act. Leave unset for dry-run. |
| `X_BEARER_TOKEN` | Required only for a live X post. |
| `GMAIL_ACCESS_TOKEN` | Required only to create a live Gmail **draft** (not an automatic send). |
| `ZAPIER_WEBHOOK_URL` | Optional default URL for live webhook/Zapier posts. |

Create the Stripe key in the Stripe Dashboard as a restricted key with **read** permissions only. The client issues GET requests only.

## Run

From the repository root:

```bash
# Example seed: unverified totals, no invented revenue
python3 -m fleet_autopilot scoreboard --example --output-dir fleet_autopilot/data/scoreboard

# Live Stripe read (still no writes) plus an optional reviewed Cash App CSV
python3 -m fleet_autopilot scoreboard \
  --manual-csv /absolute/path/reviewed-cashapp.csv \
  --cashapp-complete \
  --output-dir fleet_autopilot/data/scoreboard

# Or score a previously normalized export
python3 -m fleet_autopilot scoreboard --input /absolute/path/payments.json

python3 -m fleet_autopilot run-triggers --dry-run

python3 -m fleet_autopilot brain add \
  --kind fact \
  --title "Abbot Kinney listing" \
  --body "Venetian Threads LLC, Venice CA 90291." \
  --source operator \
  --actor marcel

python3 -m fleet_autopilot brain search "Abbot Kinney"
```

Scoreboard files: `scoreboard.md`, `scoreboard.csv`, `scoreboard.json`.

## Manual CSV

Header (see `config/example-manual-payments.csv`, which is header-only on purpose):

```text
source,account,payment_id,paid_at,amount_cents,refunded_cents,currency,status,test,bot,stripe_payment_link_id,stripe_product_id,business_sale,evidence,economic_id
```

Cash App rows must set `business_sale=true` and include `evidence` from the original receipt. Leave `bot` empty unless the source record supports attribution.

Pass `--cashapp-complete` only after every Cash App receipt for the period has been reviewed. Otherwise Cash App coverage stays false and totals remain unverified.

## Triggers

Edit `config/triggers.yaml`. Each rule has `when` and `then`. Supported `when.type` values:

- `schedule` with `cadence: daily`
- `outreach_no_reply` with `days: N`
- `new_payment`
- `rescope_bot`

`python3 -m fleet_autopilot run-triggers --dry-run` writes queued actions to `fleet_autopilot/data/queued-actions.json`. Tests never set `FLEET_AUTOPILOT_LIVE` and never send.

A live send requires **both** `FLEET_AUTOPILOT_LIVE=1` **and** `run-triggers --live`. GitHub Actions always passes `--dry-run`.

## Tests

```bash
python3 -m pytest -q
```

Tests use synthetic in-memory payments and a mocked Stripe reader. They do not write live revenue data and they do not send posts, email, or webhooks.

## GitHub Actions

`.github/workflows/fleet-autopilot.yml` runs tests on every push and pull request, and on a daily cron it rebuilds the scoreboard and runs triggers in dry-run. If `STRIPE_API_KEY` is not configured as a repository secret, the daily job uses the labeled example seed so it cannot invent revenue.

## Public-repo rules

- No API keys in git.
- No customer names, emails, or addresses in committed files or Stripe-normalized records.
- No live revenue totals in committed files.
- Example outreach leads are labeled EXAMPLE and are not real people.
