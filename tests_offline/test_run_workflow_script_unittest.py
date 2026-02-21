"""Offline unit tests for run_workflow script exit-code behavior."""

from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import io
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import run_workflow


def _make_args() -> argparse.Namespace:
    return argparse.Namespace(
        workflow="dummy-workflow.json",
        actor="offline-test",
        rollout_mode="full",
        canary_percent=0,
        audit_path="dummy-audit.jsonl",
        pretty=False,
    )


class TestRunWorkflowScript(unittest.TestCase):
    def test_main_returns_zero_when_all_results_are_success(self) -> None:
        tasks = [object(), object()]
        results = [
            SimpleNamespace(
                run_id="run-1",
                task_id="task-1",
                status="succeeded",
                output={"ok": True},
                error=None,
            ),
            SimpleNamespace(
                run_id="run-1",
                task_id="task-2",
                status="succeeded",
                output={"ok": True},
                error=None,
            ),
        ]

        engine = SimpleNamespace(run=lambda _tasks, actor: results)
        stdout = io.StringIO()
        with patch("scripts.run_workflow.parse_args", return_value=_make_args()), patch(
            "scripts.run_workflow.load_workflow_definition",
            return_value={"name": "dummy", "tasks": [{"task_id": "t1"}, {"task_id": "t2"}]},
        ), patch("scripts.run_workflow.build_tasks", return_value=tasks), patch(
            "scripts.run_workflow.create_default_registry",
            return_value=object(),
        ), patch(
            "scripts.run_workflow.create_engine",
            return_value=engine,
        ), redirect_stdout(
            stdout
        ):
            code = run_workflow.main()

        payload = json.loads(stdout.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(payload["result_count"], 2)
        self.assertTrue(all(item["status"] == "succeeded" for item in payload["results"]))

    def test_main_returns_one_when_any_result_is_failed(self) -> None:
        tasks = [object(), object()]
        results = [
            SimpleNamespace(
                run_id="run-2",
                task_id="task-ok",
                status="succeeded",
                output={"ok": True},
                error=None,
            ),
            SimpleNamespace(
                run_id="run-2",
                task_id="task-ng",
                status="failed",
                output={},
                error="boom",
            ),
        ]

        engine = SimpleNamespace(run=lambda _tasks, actor: results)
        stdout = io.StringIO()
        with patch("scripts.run_workflow.parse_args", return_value=_make_args()), patch(
            "scripts.run_workflow.load_workflow_definition",
            return_value={"name": "dummy", "tasks": [{"task_id": "t1"}, {"task_id": "t2"}]},
        ), patch("scripts.run_workflow.build_tasks", return_value=tasks), patch(
            "scripts.run_workflow.create_default_registry",
            return_value=object(),
        ), patch(
            "scripts.run_workflow.create_engine",
            return_value=engine,
        ), redirect_stdout(
            stdout
        ):
            code = run_workflow.main()

        payload = json.loads(stdout.getvalue())
        self.assertEqual(code, 1)
        self.assertEqual(payload["result_count"], 2)
        self.assertTrue(any(item["status"] == "failed" for item in payload["results"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
