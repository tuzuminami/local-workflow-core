# Architecture

## Core Boundaries
- `domain`: business objects and execution semantics.
- `ports`: stable contracts for external dependencies.
- `adapters`: concrete integrations behind contracts.
- `orchestration`: workflow execution, retries, status transition.
- `transform`: canonical data normalization.
- `audit`: append-only, tamper-evident event trail.

## Data Flow
1. Ingest source payload from ERP/SaaS/Excel adapter.
2. Transform into canonical schema.
3. Execute workflow task.
4. Append audit event with chain hash.
5. Return deterministic execution result.

## Adapter Routing
- `AdapterRegistry` dispatches each task by `task.adapter_name`.
- Built-in adapters:
  - `in_memory` for local bootstrap/testing.
  - `csv` for local CSV ingestion and lookup.
  - `canonical` for canonical schema conversion and field validation.
  - `erp_sqlite` for ERP-like SQL access in local environments.
  - `saas_http` for SaaS-style HTTP integration with auth modes:
    - API key header,
    - bearer token (direct or environment variable),
    - OAuth2 client credentials.

## Migration Model
- stage 1: shadow mode (observe only),
- stage 2: canary mode (partial write),
- stage 3: full mode (primary write),
- rollback: task or route-level fallback.

`RolloutPolicy` supports:
- `full`: always primary adapter,
- `shadow`: run primary + shadow adapter and audit diff,
- `canary`: deterministic bucket routing by `run_id:task_id`.

## Offline Governance Flow
Operational controls are designed to run locally and independently from external services.

Default command:
1. `make verify-governance-offline`

Expanded execution order:
1. `make run-workflows`
2. `make sbom-offline`
3. `make sbom-gate-offline`
4. `make rollout-guard-offline`
5. `make sli-history-offline`
6. `make sli-gate-offline`
7. `make audit-integrity-gate-offline`
8. `make gate-offline`
9. `make checksum-gate-offline`

Optional baseline refresh:
- `make checksum-manifest-offline` before checksum validation when you intentionally update the reference manifest.

Control responsibilities:
- `sbom-offline`: produce offline SBOM evidence for the current build inputs.
- `sbom-gate-offline`: enforce SBOM policy checks before release progression.
- `rollout-guard-offline`: evaluate rollout safety constraints for `shadow/canary/full`.
- `sli-history-offline`: capture SLI trend history for regression-oriented review.
- `sli-gate-offline`: enforce SLI thresholds before promotion.
- `audit-integrity-gate-offline`: enforce audit ledger continuity and minimum evidence volume.
- `gate-offline`: enforce OSS governance/security inputs.
- `checksum-gate-offline`: enforce checksum integrity against the reference manifest.

## Operator Experience
- A lightweight web console orchestrates the workflow described above for non-engineer operators.  
- The console sequences each gate command, surfaces `shadow/canary/full` transitions, and highlights enforcement results (`CANARY_HOLD`, `ROLLBACK`) so that stage migration can proceed without shell usage.  
- Execution evidence (SLI JSON, audit logs, gate output) is archived for compliance, mirroring the CLI steps in `make verify-governance-offline`.

## Task-to-Task Data References
Workflow payload supports references:
- `$task.<task_id>`: full output of a previous task.
- `$task.<task_id>.<field>...`: nested field from previous task output.
- `$prev`: full output of immediately previous task.
- `$prev.<field>...`: nested field from previous task output.
