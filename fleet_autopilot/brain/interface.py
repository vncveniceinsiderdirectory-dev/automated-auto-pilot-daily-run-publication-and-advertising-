"""Brain store interface. Swap SqliteMarkdownBrain for Basic Memory or Graphiti later."""
from __future__ import annotations

from typing import Protocol

RECORD_KINDS = ("fact", "decision", "lead", "revenue_event")


class BrainStore(Protocol):
    def add(
        self,
        kind: str,
        title: str,
        body: str,
        provenance: dict,
        metadata: dict | None = None,
    ) -> dict:
        ...

    def get(self, record_id: str) -> dict | None:
        ...

    def search(self, query: str, kind: str | None = None, limit: int = 20) -> list[dict]:
        ...

    def list_kind(self, kind: str) -> list[dict]:
        ...


def validate_kind(kind: str) -> str:
    if kind not in RECORD_KINDS:
        raise ValueError(f"kind must be one of: {', '.join(RECORD_KINDS)}")
    return kind


def validate_provenance(provenance: dict) -> dict:
    if not isinstance(provenance, dict):
        raise ValueError("provenance must be an object")
    source = provenance.get("source")
    actor = provenance.get("actor")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("provenance.source is required")
    if not isinstance(actor, str) or not actor.strip():
        raise ValueError("provenance.actor is required")
    cleaned = {
        "source": source.strip(),
        "actor": actor.strip(),
        "recorded_at": provenance.get("recorded_at"),
        "evidence": provenance.get("evidence") or "",
    }
    return cleaned
