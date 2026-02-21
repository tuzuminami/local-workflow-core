"""Offline test suite using only Python standard library."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from local_workflow_core.adapters.in_memory import InMemoryAdapter
from local_workflow_core.audit.ledger import FileAuditLedger
from local_workflow_core.domain.models import AuditEvent, WorkflowTask
from local_workflow_core.orchestration.engine import WorkflowEngine
from local_workflow_core.transform.canonical import CanonicalTransformer


class TestCanonicalTransformer(unittest.TestCase):
    def test_to_canonical_success(self) -> None:
        transformer = CanonicalTransformer(schema_version="1.0.0")
        result = transformer.to_canonical(
            source_system="excel",
            record_id="row-1",
            payload={"entity_type": "order", "value": 100},
        )
        self.assertEqual(result.source_system, "excel")
        self.assertEqual(result.record_id, "row-1")
        self.assertEqual(result.entity_type, "order")
        self.assertEqual(result.schema_version, "1.0.0")


class TestAuditLedger(unittest.TestCase):
    def test_append_event(self) -> None:
        with TemporaryDirectory() as td:
            ledger_path = Path(td) / "audit.jsonl"
            ledger = FileAuditLedger(ledger_path)
            event = AuditEvent(
                event_id="e1",
                run_id="r1",
                event_type="workflow.started",
                actor="test",
                payload_hash="abc",
                prev_hash="",
            )
            event_hash = ledger.append(event)
            self.assertEqual(len(event_hash), 64)
            self.assertEqual(ledger.last_hash(), event_hash)


class TestWorkflowEngine(unittest.TestCase):
    def test_engine_runs_tasks(self) -> None:
        with TemporaryDirectory() as td:
            adapter = InMemoryAdapter()
            adapter.register("echo", lambda payload: {"echo": payload["message"]})
            ledger = FileAuditLedger(Path(td) / "audit.jsonl")
            engine = WorkflowEngine(adapter=adapter, audit=ledger)
            tasks = [
                WorkflowTask(
                    task_id="t1",
                    adapter_name="in_memory",
                    action="echo",
                    payload={"message": "hello"},
                    retries=0,
                )
            ]
            results = engine.run(tasks, actor="tester")
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].status, "succeeded")
            self.assertEqual(results[0].output["echo"], "hello")

    def test_engine_reference_resolution_error_does_not_crash_workflow(self) -> None:
        with TemporaryDirectory() as td:
            adapter = InMemoryAdapter()
            adapter.register("echo", lambda payload: {"echo": payload["message"]})
            ledger_path = Path(td) / "audit.jsonl"
            ledger = FileAuditLedger(ledger_path)
            engine = WorkflowEngine(adapter=adapter, audit=ledger)
            tasks = [
                WorkflowTask(
                    task_id="bad-ref",
                    adapter_name="in_memory",
                    action="echo",
                    payload={"message": "$task.missing.output"},
                    retries=0,
                ),
                WorkflowTask(
                    task_id="after-bad-ref",
                    adapter_name="in_memory",
                    action="echo",
                    payload={"message": "ok"},
                    retries=0,
                ),
            ]

            results = engine.run(tasks, actor="tester")

            self.assertEqual(len(results), 2)
            self.assertEqual(results[0].task_id, "bad-ref")
            self.assertEqual(results[0].status, "failed")
            self.assertIn("task output not found for reference", results[0].error or "")
            self.assertEqual(results[1].task_id, "after-bad-ref")
            self.assertEqual(results[1].status, "succeeded")
            self.assertEqual(results[1].output["echo"], "ok")

            event_types: list[str] = []
            with ledger_path.open("r", encoding="utf-8") as handle:
                for line in handle:
                    if not line.strip():
                        continue
                    event = json.loads(line)
                    event_types.append(event["event"]["event_type"])

            self.assertIn("task.failed", event_types)
            self.assertEqual(event_types[-1], "workflow.completed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
