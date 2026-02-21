"""Offline minimum contract tests for built-in adapters."""

from __future__ import annotations

import csv
import json
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
import unittest
from unittest.mock import patch

from local_workflow_core.adapters.canonical import CanonicalAdapter
from local_workflow_core.adapters.csv_file import CSVFileAdapter
from local_workflow_core.adapters.erp_sqlite import SQLiteERPAdapter
from local_workflow_core.adapters.in_memory import InMemoryAdapter
from local_workflow_core.adapters.saas_http import HTTPSaaSAdapter
from local_workflow_core.domain.models import WorkflowTask
from local_workflow_core.ports.adapter_contracts import AdapterContractSpec
from local_workflow_core.ports.adapter_contracts import SupportsExecute
from local_workflow_core.ports.adapter_contracts import assert_execute_returns_dict
from local_workflow_core.ports.adapter_contracts import assert_unsupported_action_raises
from local_workflow_core.runtime.sample_data import init_sample_erp_db


class _FakeResponse:
    def __init__(self, status: int, headers: dict[str, str], body: dict[str, Any] | str) -> None:
        self.status = status
        self.headers = headers
        self._body = body

    def read(self) -> bytes:
        if isinstance(self._body, str):
            return self._body.encode("utf-8")
        return json.dumps(self._body).encode("utf-8")

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:  # noqa: ANN001, ANN201
        return False


def _fake_urlopen(req, timeout: float = 5.0):  # noqa: ANN001, ARG001
    if req.full_url.endswith("/health") and req.get_method() == "GET":
        return _FakeResponse(
            status=200,
            headers={"Content-Type": "application/json"},
            body={"status": "ok"},
        )
    return _FakeResponse(
        status=404,
        headers={"Content-Type": "application/json"},
        body={"error": "not_found"},
    )


class TestAdapterContracts(unittest.TestCase):
    def _assert_minimum_contract(
        self,
        *,
        adapter: SupportsExecute,
        spec: AdapterContractSpec,
        success_task: WorkflowTask,
        assert_success: Callable[[dict[str, Any]], None],
    ) -> None:
        result = adapter.execute(success_task)
        output = assert_execute_returns_dict(result, adapter_name=spec.adapter_name)
        assert_success(output)
        assert_unsupported_action_raises(adapter, spec=spec)

    def test_in_memory_contract(self) -> None:
        adapter = InMemoryAdapter()
        adapter.register("echo", lambda payload: {"echo": payload["message"]})
        spec = AdapterContractSpec(adapter_name="in_memory", unsupported_action_error=KeyError)

        def assert_success(output: dict[str, Any]) -> None:
            self.assertEqual(output["echo"], "hello")

        self._assert_minimum_contract(
            adapter=adapter,
            spec=spec,
            success_task=WorkflowTask(
                task_id="contract-in-memory-success",
                adapter_name="in_memory",
                action="echo",
                payload={"message": "hello"},
            ),
            assert_success=assert_success,
        )

    def test_csv_contract(self) -> None:
        with TemporaryDirectory() as td:
            csv_path = Path(td) / "orders.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=["order_id", "amount"])
                writer.writeheader()
                writer.writerow({"order_id": "A-1", "amount": "100"})
                writer.writerow({"order_id": "A-2", "amount": "200"})

            adapter = CSVFileAdapter()
            spec = AdapterContractSpec(adapter_name="csv", unsupported_action_error=ValueError)

            def assert_success(output: dict[str, Any]) -> None:
                self.assertEqual(output["count"], 2)
                self.assertEqual(output["rows"][0]["order_id"], "A-1")

            self._assert_minimum_contract(
                adapter=adapter,
                spec=spec,
                success_task=WorkflowTask(
                    task_id="contract-csv-success",
                    adapter_name="csv",
                    action="load_csv",
                    payload={"path": str(csv_path)},
                ),
                assert_success=assert_success,
            )

    def test_canonical_contract(self) -> None:
        adapter = CanonicalAdapter(schema_version="1.0.0")
        spec = AdapterContractSpec(adapter_name="canonical", unsupported_action_error=ValueError)

        def assert_success(output: dict[str, Any]) -> None:
            self.assertEqual(output["schema_version"], "1.0.0")
            self.assertEqual(output["entity_type"], "order")

        self._assert_minimum_contract(
            adapter=adapter,
            spec=spec,
            success_task=WorkflowTask(
                task_id="contract-canonical-success",
                adapter_name="canonical",
                action="to_canonical",
                payload={
                    "source_system": "csv",
                    "record_id": "ORD-1",
                    "record": {"entity_type": "order", "amount": 100},
                },
            ),
            assert_success=assert_success,
        )

    def test_erp_sqlite_contract(self) -> None:
        with TemporaryDirectory() as td:
            db_path = Path(td) / "erp.db"
            init_sample_erp_db(db_path)
            adapter = SQLiteERPAdapter()
            spec = AdapterContractSpec(adapter_name="erp_sqlite", unsupported_action_error=ValueError)

            def assert_success(output: dict[str, Any]) -> None:
                self.assertGreaterEqual(output["count"], 1)
                self.assertIn("order_id", output["rows"][0])

            self._assert_minimum_contract(
                adapter=adapter,
                spec=spec,
                success_task=WorkflowTask(
                    task_id="contract-erp-sqlite-success",
                    adapter_name="erp_sqlite",
                    action="query",
                    payload={
                        "db_path": str(db_path),
                        "sql": "SELECT order_id FROM erp_orders ORDER BY order_id LIMIT 1",
                    },
                ),
                assert_success=assert_success,
            )

    def test_saas_http_contract_with_mock(self) -> None:
        adapter = HTTPSaaSAdapter()
        spec = AdapterContractSpec(adapter_name="saas_http", unsupported_action_error=ValueError)

        def assert_success(output: dict[str, Any]) -> None:
            self.assertEqual(output["status"], 200)
            self.assertEqual(output["body"]["status"], "ok")

        with patch("local_workflow_core.adapters.saas_http.request.urlopen", side_effect=_fake_urlopen):
            self._assert_minimum_contract(
                adapter=adapter,
                spec=spec,
                success_task=WorkflowTask(
                    task_id="contract-saas-http-success",
                    adapter_name="saas_http",
                    action="request",
                    payload={"url": "https://mock.local/health", "method": "GET"},
                ),
                assert_success=assert_success,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
