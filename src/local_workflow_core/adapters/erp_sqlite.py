"""SQLite adapter to emulate ERP data access in local-first mode."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from local_workflow_core.domain.models import WorkflowTask


class SQLiteERPAdapter:
    """ERP-like adapter backed by SQLite."""

    def execute(self, task: WorkflowTask) -> dict[str, Any]:
        if task.action == "query":
            return self._query(task.payload)
        if task.action == "execute":
            return self._execute(task.payload)
        raise ValueError(f"unsupported erp_sqlite action: {task.action}")

    def _query(self, payload: dict[str, Any]) -> dict[str, Any]:
        db_path = self._db_path(payload)
        sql = str(payload.get("sql", "")).strip()
        params = payload.get("params", [])
        if not sql:
            raise ValueError("sql is required")
        with sqlite3.connect(db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = [dict(row) for row in conn.execute(sql, _normalize_params(params)).fetchall()]
        return {"rows": rows, "count": len(rows)}

    def _execute(self, payload: dict[str, Any]) -> dict[str, Any]:
        db_path = self._db_path(payload)
        sql = str(payload.get("sql", "")).strip()
        params = payload.get("params", [])
        if not sql:
            raise ValueError("sql is required")
        with sqlite3.connect(db_path) as conn:
            cursor = conn.execute(sql, _normalize_params(params))
            conn.commit()
            rowcount = cursor.rowcount
        return {"rowcount": rowcount}

    @staticmethod
    def _db_path(payload: dict[str, Any]) -> str:
        db_path = Path(str(payload.get("db_path", "")))
        if not str(db_path):
            raise ValueError("db_path is required")
        if not db_path.exists():
            raise FileNotFoundError(f"sqlite db not found: {db_path}")
        return str(db_path)


def _normalize_params(params: Any) -> Any:
    if isinstance(params, dict):
        return params
    if isinstance(params, list):
        return tuple(params)
    if params is None:
        return ()
    return params

