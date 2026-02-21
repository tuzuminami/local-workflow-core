"""Print SLI metrics computed from audit ledger."""

from __future__ import annotations

import argparse
import json
import sys

from local_workflow_core.observability.metrics import compute_sli_metrics
from local_workflow_core.observability.metrics import load_ledger_entries


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit-path", default="data/audit-ledger.jsonl")
    parser.add_argument("--pretty", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    entries = load_ledger_entries(args.audit_path)
    metrics = compute_sli_metrics(entries)
    if args.pretty:
        print(json.dumps(metrics, ensure_ascii=True, sort_keys=True, indent=2))
    else:
        print(json.dumps(metrics, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())

