"""Write Markdown, CSV, and JSON scoreboard files."""
from __future__ import annotations

import csv
import json
from pathlib import Path


def money(cents):
    return "Not verified" if cents is None else f"${cents / 100:,.2f}"


def render(result, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "scoreboard.json").write_text(json.dumps(result, indent=2) + "\n")
    fields = list(dict.fromkeys(field for row in result["bots"] for field in row))
    with (directory / "scoreboard.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(result["bots"])
    lines = [
        "# 2027 revenue scoreboard by bot",
        "",
        "Venetian Threads LLC · Venice, CA 90291 · Abbot Kinney corridor",
        "",
        f"Report date: {result['as_of']}. Counting period: January 1 through December 31, 2027, Pacific time.",
        "",
    ]
    if result.get("example"):
        lines += [
            "EXAMPLE DATA ONLY. These figures are not live revenue.",
            "",
        ]
    if not result["complete"]:
        lines += ["Revenue is not verified. Unknown values are not zero.", ""]
    if result["coverage_note"]:
        lines += [result["coverage_note"], ""]
    coverage = result["coverage"]
    if "shopify" not in coverage and "printify" not in coverage:
        lines += ["This report covers Stripe and any declared manual or Cash App entries.", ""]
    if "gumroad" not in coverage:
        lines += ["Gumroad is not included in this report.", ""]
    elif coverage["gumroad"]:
        lines += ["Gumroad coverage was marked complete and is included in this report.", ""]
    else:
        lines += ["Gumroad sales have not been fully verified.", ""]
    if "cashapp" not in coverage:
        lines += ["Cash App is not included in this report. Its totals and attribution exclude Cash App payments.", ""]
    elif coverage["cashapp"]:
        lines += ["Cash App coverage was marked complete and is included in this report.", ""]
    else:
        lines += ["Cash App sales have not been fully verified.", ""]
    totals = result["totals"]
    sales = totals["sales"] if totals["sales"] is not None else "Not verified"
    lines += [
        f"Gross collected: {money(totals['gross_cents'])}. Refunds: {money(totals['refunded_cents'])}. "
        f"Collected after refunds: {money(totals['net_after_refunds_cents'])}. "
        f"Paid sales: {sales}.",
        "",
        "| Bot | Gross collected | Refunds | Paid sales | Last payment (Pacific) | Sales on report date | Status | Checkout |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for bot in result["bots"]:
        sales_count = str(bot["sales"]) if bot["sales"] is not None else "Not verified"
        daily = str(bot["daily_sales"]) if bot["daily_sales"] is not None else "Not verified"
        last = bot["last_payment_date"] or ("None" if result["complete"] else "Not verified")
        checkout = f"[Stripe checkout]({bot['stripe_checkout_url']})" if bot.get("stripe_checkout_url") else ""
        name = bot["bot_name"].replace("|", "/")
        lines.append(
            f"| {name} | {money(bot['gross_cents'])} | {money(bot['refunded_cents'])} | "
            f"{sales_count} | {last} | {daily} | {bot['status']} | {checkout} |"
        )
    lines += ["", "## Re-scope flags", ""]
    if not result["complete"]:
        lines += ["Re-scope flags are withheld until revenue is verified.", ""]
    elif result.get("rescope_bots"):
        lines += ["These bots collected $0 after refunds and should be reviewed for re-scoping:", ""]
        names = {row["bot"]: row["bot_name"] for row in result["bots"]}
        for key in result["rescope_bots"]:
            lines.append(f"- {names.get(key, key)} (`{key}`)")
        lines.append("")
    else:
        lines += ["No bot is flagged for $0 re-scoping on this verified report.", ""]
    lines += [
        "A bot without direct sales may still contribute indirectly, for example by coordinating other bots. "
        "Flags are for review only and do not change or remove any bot.",
        "",
    ]
    (directory / "scoreboard.md").write_text("\n".join(lines))
    return directory
