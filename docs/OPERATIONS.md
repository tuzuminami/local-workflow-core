# OPERATIONS

## Purpose
This document defines the minimum SRE operating baseline for `local-workflow-core` in three deployment assumptions:

- Unit: single host / single process.
- HA: multiple instances behind a load balancer.
- K8s: Kubernetes-managed workload.

The requirements below are the minimum to run canary promotion safely and support deterministic rollback decisions.

## Common Minimum Requirements (All Topologies)

### Monitoring
- Health: liveness and readiness status for every running instance.
- Availability: request volume, success/error split, and non-2xx/3xx error rate.
- Saturation: CPU, memory, and disk usage for runtime and audit storage.
- Audit pipeline: detect write failures, missing audit files, and ingestion lag.

### Logging
- Use structured logs (JSON) with UTC timestamps.
- Keep an append-only audit ledger with hash-chain fields (`event_hash`, `prev_hash`).
- Include correlation keys in every workflow event:
  - `run_id`
  - `task_id`
  - `workflow_id`
  - `adapter_name` (when applicable)
  - `event_type`
- Retain audit and operational logs long enough for incident review and rollback evidence (minimum 30 days recommended).

### Minimum SLI Set
Generate and track these metrics from `sli_report`:

- `workflow_success_rate`
- `workflow_completion_rate`
- `shadow_mismatch_rate`
- `chain_breaks`
- `dependency_call_ratio`
- `audit_event_count`

### Release/Promotion Safety Floors
The minimum promotion floors must align with gate tooling:

- `workflow_success_rate >= 0.95`
- `shadow_mismatch_rate <= 0.20`
- `chain_breaks == 0`

Any violation blocks promotion and must trigger canary hold or rollback per runbook.

## Unit Deployment (Single Host)

### Monitoring Baseline
- Process is up and can execute configured workflows.
- Audit ledger file is writable and growing when runs are executed.
- Host resource alarms: CPU, memory, disk free space.

### Logging Baseline
- Store application logs and audit ledger on local disk.
- Rotate logs to prevent disk exhaustion.
- Preserve previous stable-run evidence before replacing binaries/configuration.

### SLI Operations Baseline
- Run `sli_report` after workflow test runs and before release promotion.
- Run `sli_gate_offline` before any canary percentage increase.
- If `chain_breaks > 0`, treat as rollback risk, not a warning.

## HA Deployment (Multi-Instance)

### Monitoring Baseline
- Per-instance health and aggregate service availability.
- Load balancer error rate and upstream health failures.
- Per-instance restart/crash frequency and request latency.

### Logging Baseline
- Centralize logs from all instances.
- Consolidate audit evidence so SLI is computed on complete traffic, not a subset.
- Enforce immutable/auditable storage for consolidated ledger artifacts.

### SLI Operations Baseline
- Compute `sli_report` from aggregated audit data across all active instances.
- Evaluate `rollout_guard_offline` and `sli_gate_offline` before every canary step.
- Do not promote when any instance is missing audit data for the evaluated window.

## K8s Deployment (Kubernetes)

### Monitoring Baseline
- Pod readiness/liveness failures, restart count, and `CrashLoopBackOff`.
- Deployment/ReplicaSet rollout status and unavailable replica count.
- Namespace-level resource pressure (CPU/memory throttling, storage pressure).

### Logging Baseline
- Emit structured container logs to centralized logging.
- Persist audit ledger outside ephemeral container filesystems.
- Keep rollout and audit artifacts linked to image tag and deployment revision.

### SLI Operations Baseline
- Recompute SLI per canary step from the same audit window used by rollout checks.
- Require both `sli_gate_offline` and audit integrity checks to pass before full rollout.
- Enforce automatic stop on failed gate results; do not continue progressive delivery.

## Operational Ownership Checklist
- Monitoring configured and alerting tested.
- Log retention and audit immutability confirmed.
- SLI metrics generated for the current candidate.
- Canary/rollback runbook ready and linked in release process.
