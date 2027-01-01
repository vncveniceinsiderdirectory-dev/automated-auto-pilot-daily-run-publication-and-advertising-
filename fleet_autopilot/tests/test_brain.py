from fleet_autopilot.brain.sqlite_markdown import BasicMemoryBrain, GraphitiBrain, SqliteMarkdownBrain


def test_add_search_and_provenance(tmp_path):
    store = SqliteMarkdownBrain(tmp_path / "brain")
    record = store.add(
        kind="fact",
        title="Abbot Kinney storefront",
        body="Venetian Threads LLC operates in Venice, CA 90291.",
        provenance={"source": "test", "actor": "pytest", "evidence": "synthetic fixture"},
        metadata={"neighborhood": "Abbot Kinney"},
    )
    assert record["provenance"]["source"] == "test"
    loaded = store.get(record["id"])
    assert loaded["title"] == "Abbot Kinney storefront"
    markdown = (tmp_path / "brain" / "notes" / f"fact-{record['id']}.md").read_text()
    assert "provenance" not in markdown or "source:" in markdown
    assert "Abbot Kinney" in markdown
    hits = store.search("Abbot Kinney")
    assert hits and hits[0]["id"] == record["id"]
    store.add(
        kind="lead",
        title="EXAMPLE lead",
        body="Not a real person.",
        provenance={"source": "test", "actor": "pytest"},
    )
    store.add(
        kind="decision",
        title="Keep dry-run default",
        body="Adapters stay dry-run unless explicitly enabled.",
        provenance={"source": "test", "actor": "pytest"},
    )
    store.add(
        kind="revenue_event",
        title="EXAMPLE revenue event",
        body="Synthetic event for tests. Not live revenue.",
        provenance={"source": "test", "actor": "pytest"},
    )
    assert store.search("dry-run", kind="decision")
    assert store.list_kind("lead")


def test_rejects_unknown_kind(tmp_path):
    store = SqliteMarkdownBrain(tmp_path / "brain")
    try:
        store.add(kind="note", title="x", body="y", provenance={"source": "t", "actor": "t"})
        raise AssertionError("expected kind error")
    except ValueError:
        pass


def test_future_backends_are_not_bundled():
    for cls in (BasicMemoryBrain, GraphitiBrain):
        try:
            cls()
            raise AssertionError("expected placeholder backend to refuse construction")
        except NotImplementedError:
            pass
