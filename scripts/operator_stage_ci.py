"""CI helper script: execute the operator stage migration and persist summary."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Tuple

from scripts.operator_stage_migration import run_stage


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="CI runner for operator stage migration")
    parser.add_argument("--workflow", required=True, help="workflow definition JSON")
    parser.add_argument("--stage", default="shadow", choices=["shadow", "canary", "full"])
    parser.add_argument("--canary-percent", type=int, default=10)
    parser.add_argument("--audit-dir", default="data")
    parser.add_argument("--out", default="artifacts/operator_stage_summary.json")
    return parser.parse_args()


def persist_summary(summary: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    args = parse_args()
    summary, success = run_stage(
        workflow=args.workflow,
        stage=args.stage,
        canary_percent=args.canary_percent,
        audit_dir=Path(args.audit_dir),
    )
    persist_summary(summary, Path(args.out))
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
