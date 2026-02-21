"""Shared helpers for operator-stage scripts."""

from __future__ import annotations

import json
import subprocess
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Sequence


@dataclass(frozen=True)
class StepResult:
    name: str
    cmd: Sequence[str]
    returncode: int
    stdout: str
    stderr: str


def run_subprocess(cmd: Sequence[str]) -> StepResult:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    name = Path(cmd[1]).stem if len(cmd) > 1 else " ".join(cmd)
    return StepResult(
        name=name,
        cmd=cmd,
        returncode=proc.returncode,
        stdout=proc.stdout.strip(),
        stderr=proc.stderr.strip(),
    )


def append_session_log(
    entry: dict, session_log_path: Path, *,
    ensure_dir: bool = True
) -> None:
    if ensure_dir:
        session_log_path.parent.mkdir(parents=True, exist_ok=True)
    with session_log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def build_session_entry(
    *,
    operator_id: str,
    workflow: str,
    stage: str,
    summary: dict,
    success: bool,
    command_args: dict | None = None,
    session_id: str | None = None,
) -> dict:
    entry = {
        "session_id": session_id or str(uuid.uuid4()),
        "operator_id": operator_id,
        "workflow": workflow,
        "stage": stage,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "success": success,
        "summary": summary,
    }
    if command_args is not None:
        entry["args"] = command_args
    return entry
