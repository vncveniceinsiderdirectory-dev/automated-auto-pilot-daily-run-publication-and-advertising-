import json
from pathlib import Path

from fleet_autopilot.cli import main
from fleet_autopilot.paths import EXAMPLE_PAYMENTS


def test_cli_scoreboard_example(tmp_path, capsys):
    code = main(
        [
            "scoreboard",
            "--example",
            "--as-of",
            "2027-01-01",
            "--output-dir",
            str(tmp_path),
        ]
    )
    assert code == 0
    assert (tmp_path / "scoreboard.md").exists()
    assert (tmp_path / "scoreboard.csv").exists()
    payload = json.loads((tmp_path / "scoreboard.json").read_text())
    assert payload["totals"]["gross_cents"] is None
    captured = capsys.readouterr()
    assert "not verified" in captured.out.lower()
    assert "$" not in captured.out


def test_cli_run_triggers_dry_run(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("FLEET_AUTOPILOT_LIVE", raising=False)
    queue = tmp_path / "queue.json"
    code = main(["run-triggers", "--dry-run", "--as-of", "2027-01-01", "--queue", str(queue)])
    assert code == 0
    payload = json.loads(queue.read_text())
    assert payload["dry_run"] is True
    assert payload["acted"] is False
    assert "dry_run=True" in capsys.readouterr().out


def test_cli_brain_add_and_search(tmp_path, capsys):
    brain_dir = tmp_path / "brain"
    add_code = main(
        [
            "brain",
            "add",
            "--kind",
            "fact",
            "--title",
            "Abbot Kinney hours",
            "--body",
            "EXAMPLE fact for CLI tests.",
            "--source",
            "cli-test",
            "--actor",
            "pytest",
            "--brain-dir",
            str(brain_dir),
        ]
    )
    assert add_code == 0
    search_code = main(["brain", "search", "Abbot Kinney", "--brain-dir", str(brain_dir)])
    assert search_code == 0
    output = capsys.readouterr().out
    hits = json.loads(output[output.index("[") :])
    assert hits
    assert "Abbot Kinney" in hits[0]["title"]


def test_example_payments_file_has_no_invented_revenue():
    data = json.loads(Path(EXAMPLE_PAYMENTS).read_text())
    assert data["example"] is True
    assert data["payments"] == []
    assert data["coverage"]["stripe"] is False
