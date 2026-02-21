"""Sequencer for operator-facing staged migration + gate commands."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Iterable, Sequence, Tuple

from scripts.operator_stage_common import (
    StepResult,
    append_session_log,
    build_session_entry,
    run_subprocess,
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Operator-stage migration orchestrator")
    parser.add_argument(
        "--workflow",
        required=True,
        help="Path to workflow definition JSON",
    )
    parser.add_argument(
        "--stage",
        default="shadow",
        choices=["shadow", "canary", "full"],
        help="Stage migration mode",
    )
    parser.add_argument(
        "--canary-percent",
        type=int,
        default=10,
        help="Percent of traffic routed to canary tasks",
    )
    parser.add_argument(
        "--audit-dir",
        default="data",
        help="Directory where audit/SLI artifacts are stored",
    )
    parser.add_argument(
        "--operator-id",
        default="operator-unknown",
        help="Identifier of the operator initiating the session",
    )
    parser.add_argument(
        "--session-log-path",
        default="data/operator_stage_sessions.jsonl",
        help="Path to append operator session logs",
    )
    return parser.parse_args(argv)


def build_workflow_cmd(workflow: str, audit_path: Path, stage: str, percent: int) -> list[str]:
    cmd = [
        sys.executable,
        "scripts/run_workflow.py",
        "--workflow",
        workflow,
        "--audit-path",
        str(audit_path),
        "--rollout-mode",
        stage,
        "--pretty",
    ]
    if stage == "canary":
        cmd.extend(["--canary-percent", str(percent)])
    return cmd


def run_stage(
    workflow: str,
    stage: str,
    canary_percent: int,
    audit_dir: Path,
) -> Tuple[dict, bool]:
    audit_dir.mkdir(parents=True, exist_ok=True)
    audit_path = audit_dir / "samples-audit-ledger.jsonl"
    sli_path = audit_dir / "sli-latest.json"

    steps: list[StepResult] = []

    workflow_cmd = build_workflow_cmd(workflow, audit_path, stage, canary_percent)
    steps.append(run_subprocess(workflow_cmd))

    sli_cmd = [
        sys.executable,
        "scripts/sli_report.py",
        "--audit-path",
        str(audit_path),
        "--pretty",
    ]
    sli_step = run_subprocess(sli_cmd)
    steps.append(sli_step)
    if sli_step.stdout:
        sli_path.write_text(sli_step.stdout, encoding="utf-8")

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

    summary = {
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
    success = all(step.returncode == 0 for step in steps)
    return summary, success


def main(argv: Iterable[str] | None = None) -> int:
    args = parse_args(list(argv) if argv is not None else None)
    summary, success = run_stage(
        workflow=args.workflow,
        stage=args.stage,
        canary_percent=args.canary_percent,
        audit_dir=Path(args.audit_dir),
    )
    session_entry = build_session_entry(
        operator_id=args.operator_id,
        workflow=args.workflow,
        stage=args.stage,
        summary=summary,
        success=success,
        command_args={
            "workflow": args.workflow,
            "stage": args.stage,
            "canary_percent": args.canary_percent,
            "audit_dir": args.audit_dir,
        },
    )
    append_session_log(session_entry, Path(args.session_log_path))
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
