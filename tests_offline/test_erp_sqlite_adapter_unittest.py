"""Offline tests for ERP SQLite adapter and sample DB init."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from local_workflow_core.adapters.erp_sqlite import SQLiteERPAdapter
from local_workflow_core.domain.models import WorkflowTask
from local_workflow_core.runtime.sample_data import init_sample_erp_db


class TestSQLiteERPAdapter(unittest.TestCase):
    def test_query_and_execute(self) -> None:
        with TemporaryDirectory() as td:
            db_path = Path(td) / "erp.db"
            init_sample_erp_db(db_path)
            adapter = SQLiteERPAdapter()

            query_result = adapter.execute(
                WorkflowTask(
                    task_id="q1",
                    adapter_name="erp_sqlite",
                    action="query",
                    payload={
                        "db_path": str(db_path),
                        "sql": "SELECT order_id, amount FROM erp_orders ORDER BY order_id",
                    },
                )
            )
            self.assertEqual(query_result["count"], 3)
            self.assertEqual(query_result["rows"][0]["order_id"], "ORD-101")

            exec_result = adapter.execute(
                WorkflowTask(
                    task_id="u1",
                    adapter_name="erp_sqlite",
                    action="execute",
                    payload={
                        "db_path": str(db_path),
                        "sql": "UPDATE erp_orders SET amount = amount + 100 WHERE order_id = ?",
                        "params": ["ORD-101"],
                    },
                )
            )
            self.assertEqual(exec_result["rowcount"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)

