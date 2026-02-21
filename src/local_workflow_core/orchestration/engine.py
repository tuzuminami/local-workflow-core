"""Workflow engine with retry and audit hooks."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from dataclasses import dataclass
from uuid import uuid4

from local_workflow_core.domain.models import AuditEvent, WorkflowResult, WorkflowTask
from local_workflow_core.ports.base import AdapterPort, AuditPort
from local_workflow_core.policy.rollout import RolloutDecision, RolloutPolicy


@dataclass
class WorkflowEngine:
    adapter: AdapterPort
    audit: AuditPort
    rollout: RolloutPolicy | None = None

    def run(self, tasks: list[WorkflowTask], actor: str = "system") -> list[WorkflowResult]:
        run_id = str(uuid4())
        results: list[WorkflowResult] = []
        task_outputs: dict[str, dict] = {}
        last_output: dict | None = None
        prev_hash = self._append_audit(run_id, "workflow.started", actor, {"task_count": len(tasks)}, "")
        for task in tasks:
            attempt = 0
            routed_task = task
            rollout_mode = "full"
            while True:
                try:
                    resolved_payload = self._resolve_payload(
                        task.payload,
                        task_outputs=task_outputs,
                        last_output=last_output,
                    )
                    resolved_task = replace(task, payload=resolved_payload)
                    decision = self._decide_rollout(run_id=run_id, task=resolved_task)
                    routed_task = replace(resolved_task, adapter_name=decision.primary_adapter_name)
                    rollout_mode = decision.mode
                    output = self.adapter.execute(routed_task)
                    result = WorkflowResult(
                        run_id=run_id,
                        task_id=routed_task.task_id,
                        status="succeeded",
                        output=output,
                    )
                    results.append(result)
                    task_outputs[routed_task.task_id] = output
                    last_output = output
                    prev_hash = self._append_audit(
                        run_id,
                        "task.succeeded",
                        actor,
                        {
                            "task_id": routed_task.task_id,
                            "adapter_name": routed_task.adapter_name,
                            "rollout_mode": rollout_mode,
                            "output": output,
                        },
                        prev_hash,
                        metadata={
                            "task_id": routed_task.task_id,
                            "adapter_name": routed_task.adapter_name,
                            "rollout_mode": rollout_mode,
                        },
                    )
                    prev_hash = self._run_shadow_if_needed(
                        run_id=run_id,
                        actor=actor,
                        task=resolved_task,
                        primary_output=output,
                        decision=decision,
                        prev_hash=prev_hash,
                    )
                    break
                except Exception as exc:  # noqa: BLE001
                    if attempt >= routed_task.retries:
                        result = WorkflowResult(
                            run_id=run_id,
                            task_id=routed_task.task_id,
                            status="failed",
                            output={},
                            error=str(exc),
                        )
                        results.append(result)
                        prev_hash = self._append_audit(
                            run_id,
                            "task.failed",
                            actor,
                            {
                                "task_id": routed_task.task_id,
                                "adapter_name": routed_task.adapter_name,
                                "rollout_mode": rollout_mode,
                                "error": str(exc),
                            },
                            prev_hash,
                            metadata={
                                "task_id": routed_task.task_id,
                                "adapter_name": routed_task.adapter_name,
                                "rollout_mode": rollout_mode,
                            },
                        )
                        break
                    attempt += 1
        self._append_audit(run_id, "workflow.completed", actor, {"results": len(results)}, prev_hash)
        return results

    def _resolve_payload(self, payload: dict, task_outputs: dict[str, dict], last_output: dict | None) -> dict:
        def walk(value):
            if isinstance(value, dict):
                return {key: walk(inner) for key, inner in value.items()}
            if isinstance(value, list):
                return [walk(item) for item in value]
            if isinstance(value, str):
                return self._resolve_ref(value, task_outputs=task_outputs, last_output=last_output)
            return value

        return walk(payload)

    def _resolve_ref(self, value: str, task_outputs: dict[str, dict], last_output: dict | None):
        if not value.startswith("$"):
            return value
        if value == "$prev":
            return {} if last_output is None else last_output
        if value.startswith("$prev."):
            if last_output is None:
                raise KeyError("no previous output available for $prev reference")
            return self._dig(last_output, value[len("$prev.") :])
        if value.startswith("$task."):
            ref = value[len("$task.") :]
            parts = ref.split(".")
            if not parts:
                raise KeyError(f"invalid task reference: {value}")
            task_id = parts[0]
            if task_id not in task_outputs:
                raise KeyError(f"task output not found for reference: {value}")
            if len(parts) == 1:
                return task_outputs[task_id]
            path = ".".join(parts[1:])
            return self._dig(task_outputs[task_id], path)
        return value

    @staticmethod
    def _dig(obj: dict, path: str):
        current = obj
        for part in path.split("."):
            if not isinstance(current, dict) or part not in current:
                raise KeyError(f"path not found: {path}")
            current = current[part]
        return current

    def _decide_rollout(self, run_id: str, task: WorkflowTask) -> RolloutDecision:
        if self.rollout is None:
            return RolloutDecision(
                mode="full",
                bucket=0,
                primary_adapter_name=task.adapter_name,
                shadow_adapter_name=None,
            )
        return self.rollout.decide(run_id=run_id, task=task)

    def _run_shadow_if_needed(
        self,
        run_id: str,
        actor: str,
        task: WorkflowTask,
        primary_output: dict,
        decision: RolloutDecision,
        prev_hash: str,
    ) -> str:
        if decision.shadow_adapter_name is None:
            return prev_hash

        shadow_task = replace(task, adapter_name=decision.shadow_adapter_name)
        try:
            shadow_output = self.adapter.execute(shadow_task)
            event_type = "task.shadow_matched" if shadow_output == primary_output else "task.shadow_mismatch"
            payload = {
                "task_id": task.task_id,
                "primary_adapter": decision.primary_adapter_name,
                "shadow_adapter": decision.shadow_adapter_name,
                "primary_output": primary_output,
                "shadow_output": shadow_output,
            }
            return self._append_audit(
                run_id,
                event_type,
                actor,
                payload,
                prev_hash,
                metadata={
                    "task_id": task.task_id,
                    "primary_adapter": decision.primary_adapter_name,
                    "shadow_adapter": decision.shadow_adapter_name,
                },
            )
        except Exception as exc:  # noqa: BLE001
            payload = {
                "task_id": task.task_id,
                "shadow_adapter": decision.shadow_adapter_name,
                "error": str(exc),
            }
            return self._append_audit(
                run_id,
                "task.shadow_failed",
                actor,
                payload,
                prev_hash,
                metadata={
                    "task_id": task.task_id,
                    "shadow_adapter": decision.shadow_adapter_name,
                },
            )

    def _append_audit(
        self,
        run_id: str,
        event_type: str,
        actor: str,
        payload: dict,
        prev_hash: str,
        metadata: dict | None = None,
    ) -> str:
        payload_hash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
        event = AuditEvent(
            event_id=str(uuid4()),
            run_id=run_id,
            event_type=event_type,
            actor=actor,
            payload_hash=payload_hash,
            prev_hash=prev_hash,
            metadata={} if metadata is None else metadata,
        )
        return self.audit.append(event)
