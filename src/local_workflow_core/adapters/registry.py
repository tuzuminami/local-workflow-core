"""Adapter registry to route workflow tasks by adapter name."""

from __future__ import annotations

from typing import Any

from local_workflow_core.domain.models import WorkflowTask
from local_workflow_core.ports.base import AdapterPort


class AdapterRegistry(AdapterPort):
    """Adapter dispatcher keyed by task.adapter_name."""

    def __init__(self) -> None:
        self._adapters: dict[str, AdapterPort] = {}

    def register(self, name: str, adapter: AdapterPort) -> None:
        if not name:
            raise ValueError("adapter name is required")
        self._adapters[name] = adapter

    def execute(self, task: WorkflowTask) -> dict[str, Any]:
        adapter = self._adapters.get(task.adapter_name)
        if adapter is None:
            known = ", ".join(sorted(self._adapters.keys()))
            raise KeyError(f"unknown adapter: {task.adapter_name}; known: [{known}]")
        return adapter.execute(task)

    def list_adapters(self) -> list[str]:
        return sorted(self._adapters.keys())

