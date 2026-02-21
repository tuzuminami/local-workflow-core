"""Run workflow definitions from JSON for local-first operations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from local_workflow_core.runtime.bootstrap import build_tasks
from local_workflow_core.runtime.bootstrap import create_default_registry
from local_workflow_core.runtime.bootstrap import create_engine
from local_workflow_core.runtime.bootstrap import load_workflow_definition


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workflow", required=True, help="Path to workflow definition JSON")
    parser.add_argument("--actor", default="cli-user")
    parser.add_argument("--rollout-mode", default="full", choices=["full", "shadow", "canary"])
    parser.add_argument("--canary-percent", type=int, default=0)
    parser.add_argument("--audit-path", default="data/audit-ledger.jsonl")
    parser.add_argument("--pretty", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    workflow = load_workflow_definition(args.workflow)
    tasks = build_tasks(workflow["tasks"])
    registry = create_default_registry()
    engine = create_engine(
        rollout_mode=args.rollout_mode,
        canary_percent=args.canary_percent,
        audit_path=args.audit_path,
        registry=registry,
    )
    results = engine.run(tasks, actor=args.actor)
    output = {
        "workflow": workflow.get("name", Path(args.workflow).name),
        "task_count": len(tasks),
        "result_count": len(results),
        "results": [
            {
                "run_id": result.run_id,
                "task_id": result.task_id,
                "status": result.status,
                "output": result.output,
                "error": result.error,
            }
            for result in results
        ],
    }
    if args.pretty:
        print(json.dumps(output, ensure_ascii=True, indent=2, sort_keys=True))
    else:
        print(json.dumps(output, ensure_ascii=True))
    if any(result.status == "failed" for result in results):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
