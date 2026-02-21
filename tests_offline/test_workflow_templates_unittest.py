"""Offline tests for workflow templates and runtime bootstrap."""

from __future__ import annotations

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from local_workflow_core.runtime.bootstrap import build_tasks
from local_workflow_core.runtime.bootstrap import create_default_registry
from local_workflow_core.runtime.bootstrap import create_engine
from local_workflow_core.runtime.bootstrap import load_workflow_definition
from local_workflow_core.runtime.sample_data import init_sample_erp_db


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestWorkflowTemplates(unittest.TestCase):
    def _run_workflow(self, workflow_file: str) -> list[dict]:
        workflow_path = REPO_ROOT / "configs" / "workflows" / workflow_file
        workflow = load_workflow_definition(workflow_path)
        tasks = build_tasks(workflow["tasks"])
        with TemporaryDirectory() as td:
            audit_path = Path(td) / "audit.jsonl"
            engine = create_engine(
                rollout_mode="full",
                canary_percent=0,
                audit_path=audit_path,
                registry=create_default_registry(),
            )
            prev_cwd = Path.cwd()
            try:
                # Workflow file paths are repo-relative.
                os.chdir(REPO_ROOT)
                results = engine.run(tasks, actor="offline-test")
            finally:
                os.chdir(prev_cwd)
        return [{"task_id": r.task_id, "status": r.status, "output": r.output} for r in results]

    def test_order_intake_workflow(self) -> None:
        results = self._run_workflow("order_intake_workflow.json")
        by_task = {item["task_id"]: item for item in results}
        self.assertEqual(by_task["load_orders"]["status"], "succeeded")
        self.assertEqual(by_task["canonicalize_orders"]["status"], "succeeded")
        self.assertEqual(by_task["summarize_order_amount"]["status"], "succeeded")
        self.assertEqual(by_task["summarize_order_amount"]["output"]["count"], 3)
        self.assertEqual(by_task["summarize_order_amount"]["output"]["total"], 2850.0)

    def test_invoice_reconciliation_workflow(self) -> None:
        results = self._run_workflow("invoice_reconciliation_workflow.json")
        by_task = {item["task_id"]: item for item in results}
        self.assertEqual(by_task["reconcile_invoices"]["status"], "succeeded")
        self.assertEqual(by_task["reconcile_invoices"]["output"]["count"], 3)
        self.assertEqual(by_task["reconcile_invoices"]["output"]["mismatch_count"], 1)

    def test_journal_audit_workflow(self) -> None:
        results = self._run_workflow("journal_audit_workflow.json")
        by_task = {item["task_id"]: item for item in results}
        self.assertEqual(by_task["check_journal_balance"]["status"], "succeeded")
        self.assertFalse(by_task["check_journal_balance"]["output"]["balanced"])
        self.assertEqual(by_task["check_journal_balance"]["output"]["difference"], 50.0)

    def test_erp_order_snapshot_workflow(self) -> None:
        db_path = REPO_ROOT / "examples" / "data" / "erp_sample.db"
        init_sample_erp_db(db_path)
        results = self._run_workflow("erp_order_snapshot_workflow.json")
        by_task = {item["task_id"]: item for item in results}
        self.assertEqual(by_task["query_erp_orders"]["status"], "succeeded")
        self.assertEqual(by_task["query_erp_orders"]["output"]["count"], 3)
        self.assertEqual(by_task["summarize_erp_order_amount"]["output"]["total"], 3000.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
