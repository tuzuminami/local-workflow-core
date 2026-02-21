from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from scripts.operator_stage_migration import main as operator_main


class _DummyProcess(SimpleNamespace):
    @property
    def stderr(self) -> str:  # type: ignore[override]
        return ""


class TestOperatorStageMigration(TestCase):
    def _make_proc(self, returncode: int, stdout: str = "") -> SimpleNamespace:
        return _DummyProcess(returncode=returncode, stdout=stdout)

    @patch("scripts.operator_stage_common.subprocess.run")
    def test_all_steps_success(self, mock_run):
        mock_run.side_effect = [
            self._make_proc(0, '{"workflow": "order"}'),  # run_workflow
            self._make_proc(0, '{"workflow_success_rate": 1.0}'),  # sli_report
            self._make_proc(0, '{"decision": "GO"}'),  # rollout guard
            self._make_proc(0, "SLI_GATE_PASSED"),  # sli gate
            self._make_proc(0, "AUDIT_INTEGRITY_GATE_PASSED"),
            self._make_proc(0, "CHECKSUM_GATE_PASSED"),
        ]
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            exit_code = operator_main(
                [
                    "--workflow",
                    "configs/workflows/order_intake_workflow.json",
                    "--stage",
                    "full",
                ]
            )
        payload = json.loads(stdout.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(payload["stage"], "full")
        self.assertEqual(len(payload["steps"]), 6)
        self.assertTrue(all(step["returncode"] == 0 for step in payload["steps"]))

    @patch("scripts.operator_stage_common.subprocess.run")
    def test_halts_on_nonzero_step(self, mock_run):
        mock_run.side_effect = [
            self._make_proc(0, '{"workflow": "order"}'),
            self._make_proc(0, '{"workflow_success_rate": 1.0}'),
            self._make_proc(1, "ROLLBACK"),  # rollout guard failure
            self._make_proc(0, "SLI_GATE_PASSED"),
            self._make_proc(0, "AUDIT_INTEGRITY_GATE_PASSED"),
            self._make_proc(0, "CHECKSUM_GATE_PASSED"),
        ]
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            exit_code = operator_main(
                [
                    "--workflow",
                    "configs/workflows/order_intake_workflow.json",
                    "--stage",
                    "canary",
                    "--canary-percent",
                    "10",
                ]
            )
        payload = json.loads(stdout.getvalue())
        self.assertEqual(exit_code, 1)
        self.assertEqual(payload["stage"], "canary")
        self.assertEqual(payload["steps"][2]["returncode"], 1)
