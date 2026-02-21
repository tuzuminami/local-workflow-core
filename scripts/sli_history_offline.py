"""Append SLI snapshots to history JSONL and print rolling summaries."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

from local_workflow_core.observability.metrics import compute_sli_metrics
from local_workflow_core.observability.metrics import load_ledger_entries


SLI_KEYS = (
    "workflow_success_rate",
    "workflow_completion_rate",
    "shadow_mismatch_rate",
    "dependency_call_ratio",
    "chain_breaks",
)
LOWER_IS_WORSE = {"workflow_success_rate", "workflow_completion_rate"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit-path", default="data/samples-audit-ledger.jsonl")
    parser.add_argument("--history-path", default="data/sli-history.jsonl")
    parser.add_argument("--window-size", type=int, default=10)
    parser.add_argument("--pretty", action="store_true")
    return parser.parse_args()


def _utc_now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def _extract_metrics(record: dict[str, Any]) -> dict[str, Any]:
    metrics = record.get("metrics")
    if isinstance(metrics, dict):
        return metrics
    return record


def build_snapshot_from_audit(
    audit_path: str | Path,
    *,
    created_at: str | None = None,
) -> dict[str, Any]:
    entries = load_ledger_entries(audit_path)
    metrics = compute_sli_metrics(entries)
    return {
        "created_at": created_at or _utc_now_iso(),
        "audit_path": str(audit_path),
        "metrics": metrics,
    }


def append_snapshot(history_path: str | Path, snapshot: dict[str, Any]) -> None:
    path = Path(history_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(snapshot, ensure_ascii=True, sort_keys=True))
        handle.write("\n")


def load_history(history_path: str | Path) -> list[dict[str, Any]]:
    path = Path(history_path)
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
    return records


def append_snapshot_from_audit(
    audit_path: str | Path,
    history_path: str | Path,
    *,
    created_at: str | None = None,
) -> dict[str, Any]:
    snapshot = build_snapshot_from_audit(audit_path, created_at=created_at)
    append_snapshot(history_path, snapshot)
    return snapshot


def _avg(values: list[float]) -> float:
    if not values:
        return 0.0
    return round(sum(values) / len(values), 6)


def _worst(key: str, values: list[float]) -> float:
    if not values:
        return 0.0
    if key in LOWER_IS_WORSE:
        return round(min(values), 6)
    return round(max(values), 6)


def summarize_history(
    records: list[dict[str, Any]],
    *,
    window_size: int,
) -> dict[str, Any]:
    if window_size <= 0:
        raise ValueError("window_size must be >= 1")

    if not records:
        return {
            "history_count": 0,
            "window_count": 0,
            "window_size": window_size,
            "moving_average": {},
            "worst": {},
        }

    window = records[-window_size:]
    moving_average: dict[str, float] = {}
    worst: dict[str, float] = {}
    for key in SLI_KEYS:
        values: list[float] = []
        for record in window:
            metrics = _extract_metrics(record)
            value = metrics.get(key)
            if isinstance(value, (int, float)):
                values.append(float(value))
        if not values:
            continue
        moving_average[key] = _avg(values)
        worst[key] = _worst(key, values)

    latest_record = window[-1]
    latest_metrics = _extract_metrics(latest_record)
    return {
        "history_count": len(records),
        "window_count": len(window),
        "window_size": window_size,
        "moving_average": moving_average,
        "worst": worst,
        "latest_created_at": latest_record.get("created_at"),
        "latest_metrics": {
            key: latest_metrics.get(key)
            for key in SLI_KEYS
            if key in latest_metrics
        },
    }


def run(
    *,
    audit_path: str | Path,
    history_path: str | Path,
    window_size: int,
) -> dict[str, Any]:
    snapshot = append_snapshot_from_audit(audit_path, history_path)
    history = load_history(history_path)
    summary = summarize_history(history, window_size=window_size)
    return {
        "appended_snapshot": snapshot,
        "history_summary": summary,
    }


def main() -> int:
    args = parse_args()
    if args.window_size <= 0:
        raise ValueError("--window-size must be >= 1")
    result = run(
        audit_path=args.audit_path,
        history_path=args.history_path,
        window_size=args.window_size,
    )
    if args.pretty:
        print(json.dumps(result, ensure_ascii=True, sort_keys=True, indent=2))
    else:
        print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
