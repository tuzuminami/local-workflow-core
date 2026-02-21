"""Offline tests for SLI metrics and gates."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from local_workflow_core.domain.models import WorkflowTask
from local_workflow_core.observability.metrics import compute_sli_metrics
from local_workflow_core.observability.metrics import evaluate_sli_gate
from local_workflow_core.observability.metrics import load_ledger_entries
from local_workflow_core.runtime.bootstrap import create_default_registry
from local_workflow_core.runtime.bootstrap import create_engine


class TestSliMetrics(unittest.TestCase):
    def test_metrics_from_successful_runs(self) -> None:
        with TemporaryDirectory() as td:
            ledger_path = Path(td) / "audit.jsonl"
            engine = create_engine(
                rollout_mode="full",
                canary_percent=0,
                audit_path=ledger_path,
                registry=create_default_registry(),
            )
            tasks = [
                WorkflowTask(
                    task_id="t1",
                    adapter_name="in_memory",
                    action="echo",
                    payload={"message": "ok"},
                )
            ]
            _ = engine.run(tasks, actor="test")
            entries = load_ledger_entries(ledger_path)
            metrics = compute_sli_metrics(entries)
            self.assertGreaterEqual(metrics["workflow_success_rate"], 1.0)
            self.assertGreaterEqual(metrics["workflow_completion_rate"], 1.0)
            self.assertEqual(metrics["chain_breaks"], 0)

    def test_gate_fails_when_success_rate_too_low(self) -> None:
        with TemporaryDirectory() as td:
            ledger_path = Path(td) / "audit.jsonl"
            engine = create_engine(
                rollout_mode="full",
                canary_percent=0,
                audit_path=ledger_path,
                registry=create_default_registry(),
            )
            tasks = [
                WorkflowTask(
                    task_id="ok",
                    adapter_name="in_memory",
                    action="echo",
                    payload={"message": "ok"},
                ),
                WorkflowTask(
                    task_id="ng",
                    adapter_name="in_memory",
                    action="unknown_action",
                    payload={},
                ),
            ]
            _ = engine.run(tasks, actor="test")
            metrics = compute_sli_metrics(load_ledger_entries(ledger_path))
            ok, errors = evaluate_sli_gate(
                metrics,
                min_workflow_success_rate=0.9,
                max_shadow_mismatch_rate=1.0,
                max_chain_breaks=0,
            )
            self.assertFalse(ok)
            self.assertTrue(any("workflow_success_rate" in e for e in errors))


if __name__ == "__main__":
    unittest.main(verbosity=2)

