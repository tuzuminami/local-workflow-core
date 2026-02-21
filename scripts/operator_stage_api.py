"""Lightweight HTTP API that proxies operator stage migration runs."""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Tuple

from scripts.operator_stage_common import append_session_log, build_session_entry
from scripts.operator_stage_migration import run_stage
from scripts.operator_stage_rollback import run_rollback


def handle_request(payload: dict) -> Tuple[int, dict]:
    required = {"workflow", "stage"}
    if not required.issubset(payload):
        raise ValueError(f"missing fields: {required - set(payload)}")
    audit_dir = payload.get("audit_dir", "data")
    summary, success = run_stage(
        workflow=payload["workflow"],
        stage=payload["stage"],
        canary_percent=int(payload.get("canary_percent", 10)),
        audit_dir=Path(audit_dir),
    )
    entry = build_session_entry(
        operator_id=payload.get("operator_id", "operator-unknown"),
        workflow=payload["workflow"],
        stage=payload["stage"],
        summary=summary,
        success=success,
        command_args={
            "workflow": payload["workflow"],
            "stage": payload["stage"],
            "canary_percent": int(payload.get("canary_percent", 10)),
            "audit_dir": audit_dir,
        },
    )
    append_session_log(entry, Path(payload.get("session_log_path", "data/operator_stage_sessions.jsonl")))
    status = 200 if success else 500
    return status, {"success": success, "summary": summary, "session": entry}


def handle_rollback_request(payload: dict) -> Tuple[int, dict]:
    required = {"workflow"}
    if not required.issubset(payload):
        raise ValueError(f"missing fields: {required - set(payload)}")
    audit_dir = payload.get("audit_dir", "data")
    target_stage = payload.get("target_stage", "canary")
    summary, success = run_rollback(
        workflow=payload["workflow"],
        target_stage=str(target_stage),
        audit_dir=Path(audit_dir),
    )
    entry = build_session_entry(
        operator_id=payload.get("operator_id", "operator-unknown"),
        workflow=payload["workflow"],
        stage=summary["stage"],
        summary=summary,
        success=success,
        command_args={
            "workflow": payload["workflow"],
            "target_stage": str(target_stage),
            "audit_dir": audit_dir,
        },
    )
    append_session_log(entry, Path(payload.get("session_log_path", "data/operator_stage_sessions.jsonl")))
    status = 200 if success else 500
    return status, {"success": success, "summary": summary, "session": entry}


class OperatorHandler(BaseHTTPRequestHandler):
    def _respond(self, status: int, body: dict) -> None:
        payload = json.dumps(body, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self) -> None:
        if self.path not in {"/run-stage", "/run-rollback"}:
            self.send_error(404, "Not Found")
            return
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        try:
            payload = json.loads(body.decode("utf-8"))
            if self.path == "/run-stage":
                status, response = handle_request(payload)
            else:
                status, response = handle_rollback_request(payload)
            self._respond(status, response)
        except ValueError as exc:
            self._respond(400, {"error": str(exc)})


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Operator stage migration HTTP service")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    server = HTTPServer((args.host, args.port), OperatorHandler)
    print(f"Operator Stage API listening on http://{args.host}:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
