"""Offline SLI gate based on audit ledger metrics."""

from __future__ import annotations

import argparse
import sys

from local_workflow_core.observability.metrics import compute_sli_metrics
from local_workflow_core.observability.metrics import evaluate_sli_gate
from local_workflow_core.observability.metrics import load_ledger_entries


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit-path", default="data/audit-ledger.jsonl")
    parser.add_argument("--min-workflow-success-rate", type=float, default=0.95)
    parser.add_argument("--max-shadow-mismatch-rate", type=float, default=0.20)
    parser.add_argument("--max-chain-breaks", type=int, default=0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    entries = load_ledger_entries(args.audit_path)
    metrics = compute_sli_metrics(entries)
    ok, errors = evaluate_sli_gate(
        metrics,
        min_workflow_success_rate=args.min_workflow_success_rate,
        max_shadow_mismatch_rate=args.max_shadow_mismatch_rate,
        max_chain_breaks=args.max_chain_breaks,
    )
    if not ok:
        print("SLI_GATE_FAILED")
        for err in errors:
            print(f"- {err}")
        return 1
    print("SLI_GATE_PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())

