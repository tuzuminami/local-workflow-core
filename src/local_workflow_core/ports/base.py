"""Port contracts for adapter and audit interactions."""

from __future__ import annotations

from typing import Protocol

from local_workflow_core.domain.models import AuditEvent, CanonicalRecord, WorkflowTask


class AdapterPort(Protocol):
    def execute(self, task: WorkflowTask) -> dict:
        """Execute one workflow task against an external or local target."""


class TransformPort(Protocol):
    def to_canonical(self, source_system: str, record_id: str, payload: dict) -> CanonicalRecord:
        """Transform one source record to canonical schema."""


class AuditPort(Protocol):
    def append(self, event: AuditEvent) -> str:
        """Append one audit event and return event hash."""

