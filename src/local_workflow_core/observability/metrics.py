"""Compute SLI-style metrics from audit ledger events."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_ledger_entries(path: str | Path) -> list[dict[str, Any]]:
    ledger_path = Path(path)
    if not ledger_path.exists():
        return []
    entries: list[dict[str, Any]] = []
    with ledger_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            entries.append(json.loads(line))
    return entries


def compute_sli_metrics(entries: list[dict[str, Any]]) -> dict[str, Any]:
    workflow_started = 0
    workflow_completed = 0
    task_succeeded = 0
    task_failed = 0
    shadow_matched = 0
    shadow_mismatch = 0
    dependency_calls = 0
    local_calls = 0
    chain_breaks = 0
    run_last_hash: dict[str, str] = {}

    for entry in entries:
        event = entry.get("event", {})
        event_type = event.get("event_type", "")
        run_id = event.get("run_id", "")
        prev_hash = event.get("prev_hash", "")
        event_hash = entry.get("event_hash", "")

        expected_prev = run_last_hash.get(run_id, "")
        if expected_prev != prev_hash:
            chain_breaks += 1
        run_last_hash[run_id] = event_hash

        if event_type == "workflow.started":
            workflow_started += 1
        elif event_type == "workflow.completed":
            workflow_completed += 1
        elif event_type == "task.succeeded":
            task_succeeded += 1
            metadata = event.get("metadata", {})
            adapter_name = str(metadata.get("adapter_name", ""))
            if adapter_name == "in_memory":
                local_calls += 1
            elif adapter_name:
                dependency_calls += 1
        elif event_type == "task.failed":
            task_failed += 1
            metadata = event.get("metadata", {})
            adapter_name = str(metadata.get("adapter_name", ""))
            if adapter_name == "in_memory":
                local_calls += 1
            elif adapter_name:
                dependency_calls += 1
        elif event_type == "task.shadow_matched":
            shadow_matched += 1
        elif event_type == "task.shadow_mismatch":
            shadow_mismatch += 1

    total_tasks = task_succeeded + task_failed
    shadow_total = shadow_matched + shadow_mismatch
    dependency_total = dependency_calls + local_calls

    return {
        "workflow_started": workflow_started,
        "workflow_completed": workflow_completed,
        "task_succeeded": task_succeeded,
        "task_failed": task_failed,
        "shadow_matched": shadow_matched,
        "shadow_mismatch": shadow_mismatch,
        "chain_breaks": chain_breaks,
        "workflow_completion_rate": _ratio(workflow_completed, workflow_started),
        "workflow_success_rate": _ratio(task_succeeded, total_tasks),
        "shadow_mismatch_rate": _ratio(shadow_mismatch, shadow_total),
        "dependency_call_ratio": _ratio(dependency_calls, dependency_total),
        "audit_event_count": len(entries),
    }


def _ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 6)

def evaluate_sli_gate(
    metrics: dict[str, Any],
    *,
    min_workflow_success_rate: float,
    max_shadow_mismatch_rate: float,
    max_chain_breaks: int,
) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if metrics.get("workflow_success_rate", 0.0) < min_workflow_success_rate:
        errors.append(
            f"workflow_success_rate={metrics.get('workflow_success_rate')} "
            f"< {min_workflow_success_rate}"
        )
    if metrics.get("shadow_mismatch_rate", 0.0) > max_shadow_mismatch_rate:
        errors.append(
            f"shadow_mismatch_rate={metrics.get('shadow_mismatch_rate')} "
            f"> {max_shadow_mismatch_rate}"
        )
    if metrics.get("chain_breaks", 0) > max_chain_breaks:
        errors.append(f"chain_breaks={metrics.get('chain_breaks')} > {max_chain_breaks}")
    return (len(errors) == 0), errors
