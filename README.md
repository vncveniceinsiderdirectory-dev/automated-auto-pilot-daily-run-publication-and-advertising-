# automated-auto-pilot-daily-run-publication-and-advertising-
Venice California oakwood daily News and directory 90291 with a merchant report for Abbott Kennedy 

## Fleet autopilot

`fleet_autopilot/` is a self-contained Python package that tracks per-bot revenue, writes a daily scoreboard, evaluates dry-run posting and outreach triggers, and keeps a shared SQLite/markdown brain for Marcel Johnson's Venetian Threads LLC fleet in Venice, CA 90291.

This repository is public. Do not commit secrets, customer personal data, or live revenue figures. Example seed files are labeled EXAMPLE and contain no real payments.

### Setup

```bash
python3 -m pip install -r fleet_autopilot/requirements.txt
cp .env.example .env   # then fill in real values locally
```

Set `STRIPE_API_KEY` to a restricted **read-only** Stripe key when you want live Stripe reads. Leave `FLEET_AUTOPILOT_LIVE` unset so X, Gmail, and webhook adapters stay in dry-run.

### Run

```bash
python3 -m fleet_autopilot scoreboard --example --output-dir fleet_autopilot/data/scoreboard
python3 -m fleet_autopilot run-triggers --dry-run
python3 -m fleet_autopilot brain add --kind fact --title "Abbot Kinney listing" --body "Venetian Threads LLC, Venice CA 90291." --source operator --actor marcel
python3 -m fleet_autopilot brain search "Abbot Kinney"
python3 -m pytest -q
```

`--example` uses the labeled seed with no imported payments, so totals stay unverified rather than showing invented zeros. Full setup, CSV format, trigger rules, and safety notes are in `fleet_autopilot/README.md`. 
