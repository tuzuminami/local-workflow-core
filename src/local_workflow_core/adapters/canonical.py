"""Canonical transformation adapter."""

from __future__ import annotations

from typing import Any

from local_workflow_core.domain.models import SourceRecord
from local_workflow_core.domain.models import WorkflowTask
from local_workflow_core.transform.canonical import CanonicalTransformer


class CanonicalAdapter:
    """Adapter exposing transformation and data-quality actions."""

    def __init__(self, schema_version: str = "1.0.0") -> None:
        self.transformer = CanonicalTransformer(schema_version=schema_version)

    def execute(self, task: WorkflowTask) -> dict[str, Any]:
        if task.action == "to_canonical":
            return self._to_canonical(task.payload)
        if task.action == "canonical_from_rows":
            return self._canonical_from_rows(task.payload)
        if task.action == "validate_required_fields":
            return self._validate_required_fields(task.payload)
        raise ValueError(f"unsupported canonical action: {task.action}")

    def _to_canonical(self, payload: dict[str, Any]) -> dict[str, Any]:
        source = str(payload.get("source_system", ""))
        record_id = str(payload.get("record_id", ""))
        record = payload.get("record", {})
        canonical = self.transformer.to_canonical(source, record_id, record)
        return {
            "schema_version": canonical.schema_version,
            "entity_type": canonical.entity_type,
            "source_system": canonical.source_system,
            "record_id": canonical.record_id,
            "payload": canonical.payload,
        }

    def _canonical_from_rows(self, payload: dict[str, Any]) -> dict[str, Any]:
        rows = payload.get("rows", [])
        source_system = str(payload.get("source_system", "csv"))
        entity_type = str(payload.get("entity_type", "generic"))
        if not isinstance(rows, list):
            raise TypeError("rows must be list")
        normalized = []
        for i, row in enumerate(rows, start=1):
            source = SourceRecord(
                source_system=source_system,
                record_id=f"{entity_type}-{i}",
                payload={**dict(row), "entity_type": entity_type},
            )
            canonical = self.transformer.to_canonical(
                source_system=source.source_system,
                record_id=source.record_id,
                payload=source.payload,
            )
            normalized.append(
                {
                    "schema_version": canonical.schema_version,
                    "entity_type": canonical.entity_type,
                    "source_system": canonical.source_system,
                    "record_id": canonical.record_id,
                    "payload": canonical.payload,
                }
            )
        return {"rows": normalized, "count": len(normalized)}

    def _validate_required_fields(self, payload: dict[str, Any]) -> dict[str, Any]:
        record = payload.get("record", {})
        required_fields = payload.get("required_fields", [])
        if not isinstance(record, dict):
            raise TypeError("record must be dict")
        if not isinstance(required_fields, list):
            raise TypeError("required_fields must be list")
        missing = [field for field in required_fields if field not in record or record[field] in ("", None)]
        return {"valid": len(missing) == 0, "missing_fields": missing, "record": record}

