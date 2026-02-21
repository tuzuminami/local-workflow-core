"""In-memory adapter for local testing and bootstrap."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from local_workflow_core.domain.models import WorkflowTask


class InMemoryAdapter:
    """Dispatch tasks to registered callables by action."""

    def __init__(self) -> None:
        self._handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {}

    def register(self, action: str, handler: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
        self._handlers[action] = handler

    def execute(self, task: WorkflowTask) -> dict[str, Any]:
        if task.action not in self._handlers:
            raise KeyError(f"unknown action: {task.action}")
        return self._handlers[task.action](task.payload)

