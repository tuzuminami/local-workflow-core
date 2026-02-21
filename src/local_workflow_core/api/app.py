"""FastAPI app for local-workflow-core bootstrap."""

from __future__ import annotations

import os

from fastapi import FastAPI
from pydantic import BaseModel, Field

from local_workflow_core.domain.models import WorkflowTask
from local_workflow_core.runtime.bootstrap import create_default_registry
from local_workflow_core.runtime.bootstrap import create_engine

app = FastAPI(title="local-workflow-core", version="0.1.0")

_registry = create_default_registry()
_engine = create_engine(
    rollout_mode=os.getenv("LWC_ROLLOUT_MODE", "full"),
    canary_percent=int(os.getenv("LWC_CANARY_PERCENT", "0")),
    audit_path=os.getenv("LWC_AUDIT_PATH", "data/audit-ledger.jsonl"),
    registry=_registry,
)


class WorkflowTaskRequest(BaseModel):
    task_id: str
    adapter_name: str = Field(default="in_memory")
    action: str
    payload: dict
    retries: int = 0


class WorkflowRunRequest(BaseModel):
    actor: str = "api-user"
    tasks: list[WorkflowTaskRequest]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/config")
def config() -> dict:
    return {
        "rollout_mode": _engine.rollout.mode if _engine.rollout else "full",
        "canary_percent": _engine.rollout.canary_percent if _engine.rollout else 0,
        "adapters": _registry.list_adapters(),
    }


@app.post("/workflow-runs")
def workflow_runs(req: WorkflowRunRequest) -> dict:
    tasks = [
        WorkflowTask(
            task_id=t.task_id,
            adapter_name=t.adapter_name,
            action=t.action,
            payload=t.payload,
            retries=t.retries,
        )
        for t in req.tasks
    ]
    results = _engine.run(tasks, actor=req.actor)
    return {
        "result_count": len(results),
        "results": [
            {
                "run_id": r.run_id,
                "task_id": r.task_id,
                "status": r.status,
                "output": r.output,
                "error": r.error,
            }
            for r in results
        ],
    }
