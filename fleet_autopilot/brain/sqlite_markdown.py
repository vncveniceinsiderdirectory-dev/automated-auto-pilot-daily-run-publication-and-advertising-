"""Local SQLite index plus markdown notes. No paid memory service required."""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fleet_autopilot.brain.interface import validate_kind, validate_provenance


SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    markdown_path TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_records_kind ON records(kind);
"""


class SqliteMarkdownBrain:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.notes_dir = self.root / "notes"
        self.notes_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / "brain.sqlite"
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def add(self, kind, title, body, provenance, metadata=None) -> dict:
        kind = validate_kind(kind)
        if not isinstance(title, str) or not title.strip():
            raise ValueError("title is required")
        if not isinstance(body, str) or not body.strip():
            raise ValueError("body is required")
        provenance = validate_provenance(provenance)
        if not provenance.get("recorded_at"):
            provenance["recorded_at"] = datetime.now(timezone.utc).isoformat()
        metadata = dict(metadata or {})
        record_id = uuid.uuid4().hex
        created_at = provenance["recorded_at"]
        markdown_path = self.notes_dir / f"{kind}-{record_id}.md"
        record = {
            "id": record_id,
            "kind": kind,
            "title": title.strip(),
            "body": body.strip(),
            "provenance": provenance,
            "metadata": metadata,
            "markdown_path": str(markdown_path),
            "created_at": created_at,
        }
        markdown_path.write_text(self._to_markdown(record))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO records
                (id, kind, title, body, provenance_json, metadata_json, markdown_path, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record_id,
                    kind,
                    record["title"],
                    record["body"],
                    json.dumps(provenance),
                    json.dumps(metadata),
                    str(markdown_path),
                    created_at,
                ),
            )
            conn.commit()
        return record

    def get(self, record_id: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM records WHERE id = ?", (record_id,)).fetchone()
        return self._row_to_record(row) if row else None

    def search(self, query: str, kind: str | None = None, limit: int = 20) -> list[dict]:
        if kind:
            validate_kind(kind)
        needle = f"%{(query or '').strip()}%"
        sql = """
            SELECT * FROM records
            WHERE (title LIKE ? OR body LIKE ? OR metadata_json LIKE ?)
        """
        params: list = [needle, needle, needle]
        if kind:
            sql += " AND kind = ?"
            params.append(kind)
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._row_to_record(row) for row in rows]

    def list_kind(self, kind: str) -> list[dict]:
        validate_kind(kind)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM records WHERE kind = ? ORDER BY created_at DESC",
                (kind,),
            ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def _row_to_record(self, row) -> dict:
        return {
            "id": row["id"],
            "kind": row["kind"],
            "title": row["title"],
            "body": row["body"],
            "provenance": json.loads(row["provenance_json"]),
            "metadata": json.loads(row["metadata_json"]),
            "markdown_path": row["markdown_path"],
            "created_at": row["created_at"],
        }

    def _to_markdown(self, record: dict) -> str:
        provenance = record["provenance"]
        lines = [
            "---",
            f"id: {record['id']}",
            f"kind: {record['kind']}",
            f"title: {json.dumps(record['title'])}",
            f"source: {json.dumps(provenance['source'])}",
            f"actor: {json.dumps(provenance['actor'])}",
            f"recorded_at: {json.dumps(provenance['recorded_at'])}",
            f"evidence: {json.dumps(provenance.get('evidence') or '')}",
            "---",
            "",
            f"# {record['title']}",
            "",
            record["body"],
            "",
        ]
        if record["metadata"]:
            lines += ["## Metadata", "", "```json", json.dumps(record["metadata"], indent=2), "```", ""]
        return "\n".join(lines)


class BasicMemoryBrain:
    """Placeholder adapter. Not wired: this package does not add paid services."""

    def __init__(self, *args, **kwargs):
        raise NotImplementedError(
            "Basic Memory is not bundled. Keep using SqliteMarkdownBrain, or implement this adapter later."
        )


class GraphitiBrain:
    """Placeholder adapter. Not wired: this package does not add paid services."""

    def __init__(self, *args, **kwargs):
        raise NotImplementedError(
            "Graphiti is not bundled. Keep using SqliteMarkdownBrain, or implement this adapter later."
        )
