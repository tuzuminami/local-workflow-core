"""Offline tests for SLI history snapshot append and summary aggregation."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import sli_history_offline


class TestSliHistoryOffline(unittest.TestCase):
    def test_append_snapshot_from_audit_writes_history_jsonl(self) -> None:
        with TemporaryDirectory() as td:
            audit_path = Path(td) / "audit.jsonl"
            history_path = Path(td) / "sli-history.jsonl"
            entries = [
                {
                    "event_hash": "h1",
                    "event": {
                        "run_id": "run-1",
                        "event_type": "workflow.started",
                        "prev_hash": "",
                    },
                },
                {
                    "event_hash": "h2",
                    "event": {
                        "run_id": "run-1",
                        "event_type": "task.succeeded",
                        "prev_hash": "h1",
                        "metadata": {"adapter_name": "in_memory"},
                    },
                },
                {
                    "event_hash": "h3",
                    "event": {
                        "run_id": "run-1",
                        "event_type": "task.failed",
                        "prev_hash": "h2",
                        "metadata": {"adapter_name": "erp_sqlite"},
                    },
                },
                {
                    "event_hash": "h4",
                    "event": {
                        "run_id": "run-1",
                        "event_type": "workflow.completed",
                        "prev_hash": "h3",
                    },
                },
            ]
            with audit_path.open("w", encoding="utf-8") as handle:
                for entry in entries:
                    handle.write(json.dumps(entry, ensure_ascii=True, sort_keys=True))
                    handle.write("\n")

            snapshot = sli_history_offline.append_snapshot_from_audit(
                audit_path=audit_path,
                history_path=history_path,
                created_at="2026-02-21T00:00:00Z",
            )
            records = sli_history_offline.load_history(history_path)

            self.assertEqual(len(records), 1)
            self.assertEqual(records[0], snapshot)
            self.assertEqual(snapshot["created_at"], "2026-02-21T00:00:00Z")
            self.assertEqual(snapshot["metrics"]["workflow_started"], 1)
            self.assertEqual(snapshot["metrics"]["workflow_completed"], 1)
            self.assertEqual(snapshot["metrics"]["task_succeeded"], 1)
            self.assertEqual(snapshot["metrics"]["task_failed"], 1)
            self.assertEqual(snapshot["metrics"]["chain_breaks"], 0)
            self.assertAlmostEqual(snapshot["metrics"]["workflow_success_rate"], 0.5)
            self.assertAlmostEqual(snapshot["metrics"]["workflow_completion_rate"], 1.0)
            self.assertAlmostEqual(snapshot["metrics"]["dependency_call_ratio"], 0.5)

    def test_summarize_history_calculates_moving_average_and_worst(self) -> None:
        records = [
            {
                "created_at": "2026-02-21T00:00:00Z",
                "metrics": {
                    "workflow_success_rate": 0.90,
                    "workflow_completion_rate": 1.00,
                    "shadow_mismatch_rate": 0.10,
                    "dependency_call_ratio": 0.30,
                    "chain_breaks": 0,
                },
            },
            {
                "created_at": "2026-02-21T01:00:00Z",
                "metrics": {
                    "workflow_success_rate": 0.80,
                    "workflow_completion_rate": 0.90,
                    "shadow_mismatch_rate": 0.20,
                    "dependency_call_ratio": 0.50,
                    "chain_breaks": 2,
                },
            },
            {
                "created_at": "2026-02-21T02:00:00Z",
                "metrics": {
                    "workflow_success_rate": 1.00,
                    "workflow_completion_rate": 0.80,
                    "shadow_mismatch_rate": 0.05,
                    "dependency_call_ratio": 0.20,
                    "chain_breaks": 1,
                },
            },
        ]

        summary = sli_history_offline.summarize_history(records, window_size=2)

        self.assertEqual(summary["history_count"], 3)
        self.assertEqual(summary["window_count"], 2)
        self.assertEqual(summary["latest_created_at"], "2026-02-21T02:00:00Z")
        self.assertAlmostEqual(summary["moving_average"]["workflow_success_rate"], 0.9)
        self.assertAlmostEqual(summary["moving_average"]["workflow_completion_rate"], 0.85)
        self.assertAlmostEqual(summary["moving_average"]["shadow_mismatch_rate"], 0.125)
        self.assertAlmostEqual(summary["moving_average"]["dependency_call_ratio"], 0.35)
        self.assertAlmostEqual(summary["moving_average"]["chain_breaks"], 1.5)
        self.assertAlmostEqual(summary["worst"]["workflow_success_rate"], 0.8)
        self.assertAlmostEqual(summary["worst"]["workflow_completion_rate"], 0.8)
        self.assertAlmostEqual(summary["worst"]["shadow_mismatch_rate"], 0.2)
        self.assertAlmostEqual(summary["worst"]["dependency_call_ratio"], 0.5)
        self.assertAlmostEqual(summary["worst"]["chain_breaks"], 2.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
