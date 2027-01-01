"""Command line for the Venetian Threads fleet autopilot.

Examples:
  python -m fleet_autopilot scoreboard
  python -m fleet_autopilot run-triggers --dry-run
  python -m fleet_autopilot brain add --kind fact --title "..." --body "..." --source cli --actor operator
  python -m fleet_autopilot brain search "Abbot Kinney"
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fleet_autopilot.brain.sqlite_markdown import SqliteMarkdownBrain
from fleet_autopilot.paths import (
    DEFAULT_BRAIN_DIR,
    DEFAULT_MAP,
    DEFAULT_SCOREBOARD_DIR,
    DEFAULT_SEEN_PAYMENTS,
    EXAMPLE_MANUAL_CSV,
    EXAMPLE_OUTREACH,
    EXAMPLE_PAYMENTS,
)
from fleet_autopilot.revenue.collect import collect_payments, example_export, load_export
from fleet_autopilot.revenue.mapping import load_mapping
from fleet_autopilot.scoreboard.build import build
from fleet_autopilot.scoreboard.render import render
from fleet_autopilot.triggers.engine import run_triggers

TZ = ZoneInfo("America/Los_Angeles")


def _today() -> str:
    return datetime.now(TZ).date().isoformat()


def _load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text())


def cmd_scoreboard(args) -> int:
    mapping = load_mapping(args.map)
    as_of = args.as_of or _today()
    if args.input:
        export = load_export(args.input)
    elif args.example:
        export = example_export()
        export["as_of"] = as_of if as_of >= "2027-01-01" else export["as_of"]
    else:
        export = collect_payments(
            as_of=as_of,
            mapping_path=args.map,
            manual_csv=args.manual_csv,
            cashapp_complete=args.cashapp_complete,
        )
        export["as_of"] = as_of
    result = build(export, mapping)
    output_dir = Path(args.output_dir)
    render(result, output_dir)
    print(f"Wrote scoreboard for {len(mapping) - len([k for k in mapping if k.startswith('_')])} bots to {output_dir}")
    if not result["complete"]:
        print("Revenue is not verified. Unknown values are not zero.")
    return 0


def cmd_run_triggers(args) -> int:
    as_of = args.as_of or _today()
    context = {
        "leads": _load_json(Path(args.outreach), []),
        "payments": [],
        "seen_payment_ids": _load_json(DEFAULT_SEEN_PAYMENTS, []),
        "rescope_bots": [],
    }
    if isinstance(context["leads"], dict):
        context["leads"] = context["leads"].get("leads") or []
    scoreboard_json = Path(args.scoreboard_json)
    if scoreboard_json.exists():
        board = json.loads(scoreboard_json.read_text())
        context["payments"] = board.get("ledger") or []
        context["rescope_bots"] = board.get("rescope_bots") or []
    dry_run = True if args.dry_run or not args.live else False
    result = run_triggers(
        rules_path=args.rules,
        context=context,
        as_of=as_of,
        dry_run=dry_run,
        queue_path=args.queue,
    )
    print(f"Queued {len(result['queued'])} actions; dry_run={result['dry_run']}; acted={result['acted']}")
    print(f"Wrote {result['queue_path']}")
    return 0


def cmd_brain_add(args) -> int:
    store = SqliteMarkdownBrain(args.brain_dir)
    metadata = json.loads(args.metadata) if args.metadata else {}
    record = store.add(
        kind=args.kind,
        title=args.title,
        body=args.body,
        provenance={
            "source": args.source,
            "actor": args.actor,
            "evidence": args.evidence or "",
        },
        metadata=metadata,
    )
    print(json.dumps({"id": record["id"], "kind": record["kind"], "markdown_path": record["markdown_path"]}))
    return 0


def cmd_brain_search(args) -> int:
    store = SqliteMarkdownBrain(args.brain_dir)
    hits = store.search(args.query, kind=args.kind, limit=args.limit)
    print(json.dumps(hits, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Venetian Threads LLC fleet autopilot")
    sub = parser.add_subparsers(dest="command", required=True)

    score = sub.add_parser("scoreboard", help="Build the daily per-bot revenue scoreboard")
    score.add_argument("--as-of", dest="as_of")
    score.add_argument("--map", default=str(DEFAULT_MAP))
    score.add_argument("--input", help="Normalized payment export JSON")
    score.add_argument("--manual-csv", dest="manual_csv")
    score.add_argument("--cashapp-complete", action="store_true")
    score.add_argument("--example", action="store_true", help="Use the labeled example seed (not live revenue)")
    score.add_argument("--output-dir", default=str(DEFAULT_SCOREBOARD_DIR))
    score.set_defaults(func=cmd_scoreboard)

    triggers = sub.add_parser("run-triggers", help="Evaluate YAML triggers and queue actions")
    triggers.add_argument("--dry-run", action="store_true", default=True)
    triggers.add_argument("--live", action="store_true", help="Allow live adapter calls if FLEET_AUTOPILOT_LIVE is set")
    triggers.add_argument("--as-of", dest="as_of")
    triggers.add_argument("--rules")
    triggers.add_argument("--outreach", default=str(EXAMPLE_OUTREACH))
    triggers.add_argument("--scoreboard-json", default=str(DEFAULT_SCOREBOARD_DIR / "scoreboard.json"))
    triggers.add_argument("--queue")
    triggers.set_defaults(func=cmd_run_triggers)

    brain = sub.add_parser("brain", help="Shared knowledge store")
    brain_sub = brain.add_subparsers(dest="brain_command", required=True)

    add = brain_sub.add_parser("add", help="Add a fact, decision, lead, or revenue event")
    add.add_argument("--kind", required=True, choices=["fact", "decision", "lead", "revenue_event"])
    add.add_argument("--title", required=True)
    add.add_argument("--body", required=True)
    add.add_argument("--source", required=True)
    add.add_argument("--actor", required=True)
    add.add_argument("--evidence", default="")
    add.add_argument("--metadata", default="")
    add.add_argument("--brain-dir", default=str(DEFAULT_BRAIN_DIR))
    add.set_defaults(func=cmd_brain_add)

    search = brain_sub.add_parser("search", help="Search the shared knowledge store")
    search.add_argument("query")
    search.add_argument("--kind", choices=["fact", "decision", "lead", "revenue_event"])
    search.add_argument("--limit", type=int, default=20)
    search.add_argument("--brain-dir", default=str(DEFAULT_BRAIN_DIR))
    search.set_defaults(func=cmd_brain_search)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
