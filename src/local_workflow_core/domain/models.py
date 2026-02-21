"""Domain models for workflow orchestration, transformation, and audit."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    """Return an ISO8601 UTC timestamp."""
    return datetime.now(tz=timezone.utc).isoformat()


@dataclass(frozen=True)
class SourceRecord:
    source_system: str
    record_id: str
    payload: dict[str, Any]
    received_at: str = field(default_factory=utc_now_iso)


@dataclass(frozen=True)
class CanonicalRecord:
    schema_version: str
    entity_type: str
    payload: dict[str, Any]
    source_system: str
    record_id: str


@dataclass(frozen=True)
class WorkflowTask:
    task_id: str
    adapter_name: str
    action: str
    payload: dict[str, Any]
    retries: int = 0


@dataclass(frozen=True)
class WorkflowResult:
    run_id: str
    task_id: str
    status: str
    output: dict[str, Any]
    error: str | None = None


@dataclass(frozen=True)
class AuditEvent:
    event_id: str
    run_id: str
    event_type: str
    actor: str
    payload_hash: str
    timestamp: str = field(default_factory=utc_now_iso)
    prev_hash: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
