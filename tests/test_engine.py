from pathlib import Path

from local_workflow_core.adapters.in_memory import InMemoryAdapter
from local_workflow_core.audit.ledger import FileAuditLedger
from local_workflow_core.domain.models import WorkflowTask
from local_workflow_core.orchestration.engine import WorkflowEngine


def test_engine_runs_tasks(tmp_path: Path) -> None:
    adapter = InMemoryAdapter()
    adapter.register("echo", lambda payload: {"echo": payload["message"]})
    ledger = FileAuditLedger(tmp_path / "audit.jsonl")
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
    assert len(results) == 1
    assert results[0].status == "succeeded"
    assert results[0].output["echo"] == "hello"

