"""CSV file adapter for local data ingestion and lookup."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from local_workflow_core.domain.models import WorkflowTask


class CSVFileAdapter:
    """Adapter that reads CSV files for local-first workflows."""

    def execute(self, task: WorkflowTask) -> dict[str, Any]:
        action = task.action
        if action == "load_csv":
            return self._load_csv(task.payload)
        if action == "lookup_csv":
            return self._lookup_csv(task.payload)
        raise ValueError(f"unsupported csv action: {action}")

    def _load_csv(self, payload: dict[str, Any]) -> dict[str, Any]:
        path = Path(str(payload.get("path", "")))
        limit = int(payload.get("limit", 0))
        rows = self._read_rows(path)
        if limit > 0:
            rows = rows[:limit]
        return {"rows": rows, "count": len(rows)}

    def _lookup_csv(self, payload: dict[str, Any]) -> dict[str, Any]:
        path = Path(str(payload.get("path", "")))
        key_field = str(payload.get("key_field", ""))
        key_value = str(payload.get("key_value", ""))
        if not key_field:
            raise ValueError("key_field is required for lookup_csv")
        rows = self._read_rows(path)
        matched = [row for row in rows if str(row.get(key_field, "")) == key_value]
        return {"rows": matched, "count": len(matched)}

    def _read_rows(self, path: Path) -> list[dict[str, str]]:
        if not path.exists():
            raise FileNotFoundError(f"csv path not found: {path}")
        if path.suffix.lower() != ".csv":
            raise ValueError(f"expected .csv file: {path}")
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            return [dict(row) for row in reader]

