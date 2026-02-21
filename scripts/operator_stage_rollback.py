"""Operator rollback gate sequence for non-engineer UI."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Iterable

from scripts.operator_stage_common import (
    append_session_log,
    build_session_entry,
    run_subprocess,
    StepResult,
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Operator-stage rollback verifier")
    parser.add_argument("--workflow", required=True, help="Path to workflow definition JSON")
    parser.add_argument(
        "--target-stage",
        default="canary",
        choices=["shadow", "canary", "full"],
        help="Target stage to validate rollback against",
    )
    parser.add_argument("--audit-dir", default="data", help="Audit/SLI artifacts directory")
    parser.add_argument(
        "--operator-id",
        default="operator-unknown",
        help="Identifier of the operator initiating the rollback validation",
    )
    parser.add_argument(
        "--session-log-path",
        default="data/operator_stage_sessions.jsonl",
        help="Path to append rollback session logs",
    )
    return parser.parse_args(argv)


def build_steps(audit_dir: Path) -> list[StepResult]:
    audit_dir.mkdir(parents=True, exist_ok=True)
    audit_path = audit_dir / "samples-audit-ledger.jsonl"
    sli_path = audit_dir / "sli-latest.json"

    steps: list[StepResult] = []

    steps.append(
        run_subprocess(
            [
                sys.executable,
                "scripts/sli_report.py",
                "--audit-path",
                str(audit_path),
                "--pretty",
            ]
        )
    )

    if steps[0].stdout:
        sli_path.write_text(steps[0].stdout, encoding="utf-8")

    steps.append(
        run_subprocess(
            [
                sys.executable,
                "scripts/rollout_guard_offline.py",
                "--sli-json-path",
                str(sli_path),
                "--output-format",
                "json",
                "--pretty",
            ]
        )
    )

    steps.append(
        run_subprocess(
            [
                sys.executable,
                "scripts/sli_gate_offline.py",
                "--audit-path",
                str(audit_path),
                "--min-workflow-success-rate",
                "0.95",
                "--max-shadow-mismatch-rate",
                "0.20",
                "--max-chain-breaks",
                "0",
            ]
        )
    )

    steps.append(
        run_subprocess(
            [
                sys.executable,
                "scripts/audit_integrity_gate_offline.py",
                "--audit-path",
                str(audit_path),
                "--max-chain-breaks",
                "0",
                "--min-event-count",
                "1",
            ]
        )
    )

    steps.append(
        run_subprocess(
            [
                sys.executable,
                "scripts/checksum_gate_offline.py",
                "--file",
                "README.md",
                "--file",
                "Makefile",
                "--file",
                "pyproject.toml",
                "--manifest",
                "examples/checksum_manifest.json",
            ]
        )
    )

    return steps


def build_summary(workflow: str, stage: str, steps: list[StepResult]) -> dict:
    return {
        "stage": stage,
        "workflow": workflow,
        "steps": [
            {
                "name": step.name,
                "returncode": step.returncode,
                "cmd": step.cmd,
                "stdout": step.stdout,
                "stderr": step.stderr,
            }
            for step in steps
        ],
    }


def run_rollback(
    *,
    workflow: str,
    target_stage: str,
    audit_dir: Path,
) -> tuple[dict, bool]:
    if target_stage not in {"shadow", "canary", "full"}:
        raise ValueError(f"invalid target_stage: {target_stage}")
    steps = build_steps(audit_dir)
    summary = build_summary(workflow, f"rollback-{target_stage}", steps)
    success = all(step.returncode == 0 for step in steps)
    return summary, success


def main(argv: Iterable[str] | None = None) -> int:
    args = parse_args(list(argv) if argv is not None else None)

    summary, success = run_rollback(
        workflow=args.workflow,
        target_stage=args.target_stage,
        audit_dir=Path(args.audit_dir),
    )
    session_entry = build_session_entry(
        operator_id=args.operator_id,
        workflow=args.workflow,
        stage=summary["stage"],
        summary=summary,
        success=success,
        command_args={
            "workflow": args.workflow,
            "target_stage": args.target_stage,
            "audit_dir": args.audit_dir,
        },
    )
    append_session_log(session_entry, Path(args.session_log_path))
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
