"""Runtime bootstrap for engines, adapters, and workflow definitions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from local_workflow_core.adapters.canonical import CanonicalAdapter
from local_workflow_core.adapters.csv_file import CSVFileAdapter
from local_workflow_core.adapters.erp_sqlite import SQLiteERPAdapter
from local_workflow_core.adapters.in_memory import InMemoryAdapter
from local_workflow_core.adapters.registry import AdapterRegistry
from local_workflow_core.adapters.saas_http import HTTPSaaSAdapter
from local_workflow_core.audit.ledger import FileAuditLedger
from local_workflow_core.domain.models import WorkflowTask
from local_workflow_core.orchestration.engine import WorkflowEngine
from local_workflow_core.policy.rollout import RolloutPolicy


def create_default_registry() -> AdapterRegistry:
    registry = AdapterRegistry()

    in_memory = InMemoryAdapter()
    in_memory.register("echo", _echo)
    in_memory.register("summarize_amounts", _summarize_amounts)
    in_memory.register("reconcile_invoice_payment", _reconcile_invoice_payment)
    in_memory.register("detect_journal_imbalance", _detect_journal_imbalance)

    registry.register("in_memory", in_memory)
    registry.register("csv", CSVFileAdapter())
    registry.register("canonical", CanonicalAdapter(schema_version="1.0.0"))
    registry.register("erp_sqlite", SQLiteERPAdapter())
    registry.register("saas_http", HTTPSaaSAdapter())
    return registry


def create_engine(
    *,
    rollout_mode: str = "full",
    canary_percent: int = 0,
    audit_path: str | Path = "data/audit-ledger.jsonl",
    registry: AdapterRegistry | None = None,
) -> WorkflowEngine:
    active_registry = registry if registry is not None else create_default_registry()
    return WorkflowEngine(
        adapter=active_registry,
        audit=FileAuditLedger(audit_path),
        rollout=RolloutPolicy(mode=rollout_mode, canary_percent=canary_percent),
    )


def load_workflow_definition(path: str | Path) -> dict[str, Any]:
    workflow_path = Path(path)
    with workflow_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if "tasks" not in data or not isinstance(data["tasks"], list):
        raise ValueError("workflow definition must contain list field: tasks")
    return data


def build_tasks(raw_tasks: list[dict[str, Any]]) -> list[WorkflowTask]:
    tasks = []
    for item in raw_tasks:
        tasks.append(
            WorkflowTask(
                task_id=str(item["task_id"]),
                adapter_name=str(item.get("adapter_name", "in_memory")),
                action=str(item["action"]),
                payload=dict(item.get("payload", {})),
                retries=int(item.get("retries", 0)),
            )
        )
    return tasks


def _echo(payload: dict[str, Any]) -> dict[str, Any]:
    return payload


def _summarize_amounts(payload: dict[str, Any]) -> dict[str, Any]:
    rows = payload.get("rows", [])
    field = str(payload.get("field", "amount"))
    total = 0.0
    for row in rows:
        raw = row.get(field, 0) if isinstance(row, dict) else 0
        try:
            total += float(raw)
        except (TypeError, ValueError):
            continue
    return {"count": len(rows), "field": field, "total": total}


def _reconcile_invoice_payment(payload: dict[str, Any]) -> dict[str, Any]:
    invoices = payload.get("invoices", [])
    payments = payload.get("payments", [])

    invoice_map: dict[str, float] = {}
    payment_map: dict[str, float] = {}

    for row in invoices:
        key = str(row.get("invoice_id", ""))
        if not key:
            continue
        invoice_map[key] = invoice_map.get(key, 0.0) + _to_float(row.get("amount", 0))

    for row in payments:
        key = str(row.get("invoice_id", ""))
        if not key:
            continue
        payment_map[key] = payment_map.get(key, 0.0) + _to_float(row.get("amount", 0))

    reconciled = []
    for invoice_id, invoice_total in sorted(invoice_map.items()):
        paid_total = payment_map.get(invoice_id, 0.0)
        status = "matched" if abs(invoice_total - paid_total) < 1e-9 else "mismatch"
        reconciled.append(
            {
                "invoice_id": invoice_id,
                "invoice_total": invoice_total,
                "paid_total": paid_total,
                "status": status,
            }
        )
    mismatches = [item for item in reconciled if item["status"] != "matched"]
    return {
        "count": len(reconciled),
        "mismatch_count": len(mismatches),
        "rows": reconciled,
    }


def _detect_journal_imbalance(payload: dict[str, Any]) -> dict[str, Any]:
    rows = payload.get("rows", [])
    debit_total = 0.0
    credit_total = 0.0
    for row in rows:
        debit_total += _to_float(row.get("debit", 0))
        credit_total += _to_float(row.get("credit", 0))
    diff = round(debit_total - credit_total, 6)
    return {
        "debit_total": debit_total,
        "credit_total": credit_total,
        "difference": diff,
        "balanced": abs(diff) < 1e-9,
    }


def _to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
