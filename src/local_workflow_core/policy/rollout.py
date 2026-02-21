"""Rollout policy for full/shadow/canary execution."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from local_workflow_core.domain.models import WorkflowTask


@dataclass(frozen=True)
class RolloutDecision:
    mode: str
    bucket: int
    primary_adapter_name: str
    shadow_adapter_name: str | None


class RolloutPolicy:
    """Deterministic rollout strategy for staged migration."""

    def __init__(self, mode: str = "full", canary_percent: int = 0) -> None:
        if mode not in {"full", "shadow", "canary"}:
            raise ValueError("mode must be one of: full, shadow, canary")
        if not 0 <= canary_percent <= 100:
            raise ValueError("canary_percent must be in [0, 100]")
        self.mode = mode
        self.canary_percent = canary_percent

    def decide(self, run_id: str, task: WorkflowTask) -> RolloutDecision:
        bucket = self._bucket(run_id=run_id, task_id=task.task_id)
        primary = task.adapter_name
        shadow = None

        if self.mode == "canary":
            canary_adapter = task.payload.get("canary_adapter_name")
            if canary_adapter and bucket < self.canary_percent:
                primary = str(canary_adapter)

        if self.mode == "shadow":
            shadow_adapter = task.payload.get("shadow_adapter_name")
            if shadow_adapter:
                shadow = str(shadow_adapter)

        return RolloutDecision(
            mode=self.mode,
            bucket=bucket,
            primary_adapter_name=primary,
            shadow_adapter_name=shadow,
        )

    @staticmethod
    def _bucket(run_id: str, task_id: str) -> int:
        material = f"{run_id}:{task_id}".encode("utf-8")
        digest = hashlib.sha256(material).hexdigest()
        return int(digest[:8], 16) % 100

