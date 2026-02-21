"""Offline tests for adapter registry, csv adapter, and rollout policy."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from local_workflow_core.adapters.csv_file import CSVFileAdapter
from local_workflow_core.adapters.in_memory import InMemoryAdapter
from local_workflow_core.adapters.registry import AdapterRegistry
from local_workflow_core.audit.ledger import FileAuditLedger
from local_workflow_core.domain.models import WorkflowTask
from local_workflow_core.orchestration.engine import WorkflowEngine
from local_workflow_core.policy.rollout import RolloutPolicy


class TestCSVAdapter(unittest.TestCase):
    def test_load_csv_and_lookup(self) -> None:
        with TemporaryDirectory() as td:
            csv_path = Path(td) / "orders.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=["order_id", "amount"])
                writer.writeheader()
                writer.writerow({"order_id": "A-1", "amount": "100"})
                writer.writerow({"order_id": "A-2", "amount": "200"})

            adapter = CSVFileAdapter()
            load_result = adapter.execute(
                WorkflowTask(
                    task_id="t-load",
                    adapter_name="csv",
                    action="load_csv",
                    payload={"path": str(csv_path)},
                )
            )
            self.assertEqual(load_result["count"], 2)

            lookup_result = adapter.execute(
                WorkflowTask(
                    task_id="t-lookup",
                    adapter_name="csv",
                    action="lookup_csv",
                    payload={"path": str(csv_path), "key_field": "order_id", "key_value": "A-2"},
                )
            )
            self.assertEqual(lookup_result["count"], 1)
            self.assertEqual(lookup_result["rows"][0]["amount"], "200")


class TestAdapterRegistry(unittest.TestCase):
    def test_dispatch_and_unknown_adapter(self) -> None:
        registry = AdapterRegistry()
        base = InMemoryAdapter()
        base.register("echo", lambda payload: payload)
        registry.register("in_memory", base)
        result = registry.execute(
            WorkflowTask(
                task_id="t1",
                adapter_name="in_memory",
                action="echo",
                payload={"msg": "ok"},
            )
        )
        self.assertEqual(result["msg"], "ok")
        with self.assertRaises(KeyError):
            registry.execute(
                WorkflowTask(
                    task_id="t2",
                    adapter_name="missing",
                    action="echo",
                    payload={},
                )
            )


class TestRolloutPolicyAndEngine(unittest.TestCase):
    def test_canary_routes_to_canary_adapter(self) -> None:
        with TemporaryDirectory() as td:
            registry = AdapterRegistry()
            base = InMemoryAdapter()
            base.register("echo", lambda payload: {"from": "base"})
            canary = InMemoryAdapter()
            canary.register("echo", lambda payload: {"from": "canary"})
            registry.register("base", base)
            registry.register("canary", canary)

            engine = WorkflowEngine(
                adapter=registry,
                audit=FileAuditLedger(Path(td) / "audit.jsonl"),
                rollout=RolloutPolicy(mode="canary", canary_percent=100),
            )
            tasks = [
                WorkflowTask(
                    task_id="t-canary",
                    adapter_name="base",
                    action="echo",
                    payload={"canary_adapter_name": "canary"},
                )
            ]
            results = engine.run(tasks, actor="tester")
            self.assertEqual(results[0].output["from"], "canary")

    def test_shadow_emits_mismatch_event(self) -> None:
        with TemporaryDirectory() as td:
            registry = AdapterRegistry()
            primary = InMemoryAdapter()
            primary.register("echo", lambda payload: {"v": "primary"})
            shadow = InMemoryAdapter()
            shadow.register("echo", lambda payload: {"v": "shadow"})
            registry.register("primary", primary)
            registry.register("shadow", shadow)

            ledger_path = Path(td) / "audit.jsonl"
            engine = WorkflowEngine(
                adapter=registry,
                audit=FileAuditLedger(ledger_path),
                rollout=RolloutPolicy(mode="shadow", canary_percent=0),
            )
            tasks = [
                WorkflowTask(
                    task_id="t-shadow",
                    adapter_name="primary",
                    action="echo",
                    payload={"shadow_adapter_name": "shadow"},
                )
            ]
            _ = engine.run(tasks, actor="tester")

            with ledger_path.open("r", encoding="utf-8") as handle:
                events = [json.loads(line)["event"]["event_type"] for line in handle if line.strip()]
            self.assertIn("task.shadow_mismatch", events)


if __name__ == "__main__":
    unittest.main(verbosity=2)

