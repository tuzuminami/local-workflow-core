"""Minimum adapter contract assertions for offline tests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from local_workflow_core.domain.models import WorkflowTask


class SupportsExecute(Protocol):
    """Protocol for adapters exposing execute(task)."""

    def execute(self, task: WorkflowTask) -> dict[str, Any]:
        """Execute one workflow task."""


@dataclass(frozen=True)
class AdapterContractSpec:
    """Minimum contract expectations per adapter."""

    adapter_name: str
    unsupported_action_error: type[Exception]
    unsupported_action: str = "__contract_unsupported_action__"


def assert_execute_returns_dict(result: Any, *, adapter_name: str) -> dict[str, Any]:
    """Validate that adapter.execute returns dict-like payload."""
    if not isinstance(result, dict):
        raise AssertionError(
            f"{adapter_name}.execute must return dict, got {type(result).__name__}"
        )
    return result


def assert_unsupported_action_raises(
    adapter: SupportsExecute,
    *,
    spec: AdapterContractSpec,
) -> None:
    """Validate unsupported action behavior expected by the adapter."""
    unsupported_task = WorkflowTask(
        task_id=f"contract-unsupported-{spec.adapter_name}",
        adapter_name=spec.adapter_name,
        action=spec.unsupported_action,
        payload={},
    )
    try:
        adapter.execute(unsupported_task)
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, spec.unsupported_action_error):
            return
        raise AssertionError(
            f"{spec.adapter_name}.execute raised unexpected error type: "
            f"{type(exc).__name__}; expected {spec.unsupported_action_error.__name__}"
        ) from exc
    raise AssertionError(
        f"{spec.adapter_name}.execute must raise "
        f"{spec.unsupported_action_error.__name__} for unsupported action"
    )
