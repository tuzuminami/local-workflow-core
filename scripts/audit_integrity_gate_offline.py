"""Offline gate checks for audit ledger integrity."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from local_workflow_core.observability.metrics import compute_sli_metrics
from local_workflow_core.observability.metrics import load_ledger_entries


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit-path", default="data/samples-audit-ledger.jsonl")
    parser.add_argument("--max-chain-breaks", type=int, default=0)
    parser.add_argument("--min-event-count", type=int, default=1)
    return parser.parse_args(argv)


def evaluate_audit_integrity_gate(
    metrics: dict[str, Any],
    *,
    max_chain_breaks: int,
    min_event_count: int,
) -> tuple[bool, list[str]]:
    chain_breaks = int(metrics.get("chain_breaks", 0))
    audit_event_count = int(metrics.get("audit_event_count", 0))

    errors: list[str] = []
    if chain_breaks > max_chain_breaks:
        errors.append(
            f"chain_breaks={chain_breaks} > max_chain_breaks={max_chain_breaks}"
        )
    if audit_event_count < min_event_count:
        errors.append(
            f"audit_event_count={audit_event_count} < min_event_count={min_event_count}"
        )
    return (len(errors) == 0), errors


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        entries = load_ledger_entries(args.audit_path)
        metrics = compute_sli_metrics(entries)
    except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print("AUDIT_INTEGRITY_GATE_FAILED")
        print(f"- failed to read audit ledger: {exc}")
        return 1

    ok, errors = evaluate_audit_integrity_gate(
        metrics,
        max_chain_breaks=args.max_chain_breaks,
        min_event_count=args.min_event_count,
    )
    if not ok:
        print("AUDIT_INTEGRITY_GATE_FAILED")
        for err in errors:
            print(f"- {err}")
        return 1

    print("AUDIT_INTEGRITY_GATE_PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
