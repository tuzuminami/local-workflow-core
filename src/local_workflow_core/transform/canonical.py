"""Canonical transformer implementation."""

from __future__ import annotations

from local_workflow_core.domain.models import CanonicalRecord


class CanonicalTransformer:
    """Simple canonical transformer for v0 bootstrap."""

    def __init__(self, schema_version: str = "1.0.0") -> None:
        self.schema_version = schema_version

    def to_canonical(self, source_system: str, record_id: str, payload: dict) -> CanonicalRecord:
        if not source_system:
            raise ValueError("source_system is required")
        if not record_id:
            raise ValueError("record_id is required")
        if not isinstance(payload, dict):
            raise TypeError("payload must be dict")
        entity_type = payload.get("entity_type", "generic")
        return CanonicalRecord(
            schema_version=self.schema_version,
            entity_type=entity_type,
            payload=payload,
            source_system=source_system,
            record_id=record_id,
        )

