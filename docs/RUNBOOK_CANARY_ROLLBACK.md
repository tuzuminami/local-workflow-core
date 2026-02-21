# RUNBOOK: CANARY PROMOTION AND ROLLBACK

## Purpose
This runbook defines the decision flow and required operations for canary promotion using four required inputs:

- `sli_report`
- `rollout_guard_offline`
- `sli_gate_offline`
- `audit_integrity_gate_offline`

The runbook output is exactly one decision:

- `GO`
- `CANARY_HOLD`
- `ROLLBACK`

## Required Inputs

### 1. `sli_report`
- Source of record for SLI values:
  - `workflow_success_rate`
  - `shadow_mismatch_rate`
  - `chain_breaks`
  - related supporting metrics
- Must represent the same audit window as other inputs.

### 2. `rollout_guard_offline`
- Must provide a decision (`GO`, `CANARY_HOLD`, or `ROLLBACK`) plus reasons.
- Evaluates decision thresholds from SLI data.
- Output can be consumed directly from stdout; saving to a file is optional.

### 3. `sli_gate_offline`
- Hard gate for SLI threshold compliance.
- Treat non-zero exit code or explicit failure output as gate failure.

### 4. `audit_integrity_gate_offline`
- Hard gate for audit ledger integrity/continuity.
- Treat non-zero exit code or explicit failure output as gate failure.

### Reference Command Templates
Use command equivalents in your environment; these are the expected input producers:

```bash
PYTHONPATH=src python scripts/sli_report.py \
  --audit-path data/samples-audit-ledger.jsonl \
  --pretty > data/sli-latest.json

PYTHONPATH=src python scripts/rollout_guard_offline.py \
  --sli-json-path data/sli-latest.json \
  --output-format json \
  --pretty

# Optional evidence capture:
# PYTHONPATH=src python scripts/rollout_guard_offline.py \
#   --sli-json-path data/sli-latest.json \
#   --output-format json \
#   --pretty > data/rollout-guard-latest.json

PYTHONPATH=src python scripts/sli_gate_offline.py \
  --audit-path data/samples-audit-ledger.jsonl

PYTHONPATH=src python3 scripts/audit_integrity_gate_offline.py \
  --audit-path data/samples-audit-ledger.jsonl \
  --max-chain-breaks 0 \
  --min-event-count 1
```

## Preconditions Before Decision
- All four inputs are present.
- All four inputs are generated from the same candidate revision and same audit data window.
- Input timestamps are fresh for the current promotion step.

If any precondition is not met: decision is `CANARY_HOLD`.

## Decision Procedure (Authoritative)
Apply checks in order:

1. If `audit_integrity_gate_offline` failed: `ROLLBACK`.
2. Else if `sli_gate_offline` failed: `ROLLBACK`.
3. Else if `rollout_guard_offline` decision is `ROLLBACK`: `ROLLBACK`.
4. Else if `rollout_guard_offline` decision is `CANARY_HOLD`: `CANARY_HOLD`.
5. Else if `rollout_guard_offline` decision is `GO`: `GO`.
6. Else: `CANARY_HOLD` (unexpected or unparsable output).

Conflict rule: always choose the strictest outcome. Severity order is `ROLLBACK` > `CANARY_HOLD` > `GO`.

## Operational Actions by Decision

### `GO`
1. Promote canary in controlled steps (example: 10% -> 25% -> 50% -> 100%).
2. After each step, regenerate all four inputs and re-run this decision procedure.
3. Continue only if result remains `GO`.
4. Record decision evidence (inputs, timestamps, revision, operator).
5. At 100% stable canary, complete promotion to full rollout mode per environment policy.
6. Environment execution examples:
   - Unit/HA: set `LWC_ROLLOUT_MODE=canary` and update `LWC_CANARY_PERCENT` for each step.
   - K8s: apply next canary step and verify with `kubectl rollout status deployment/<name> -n <namespace>`.

### `CANARY_HOLD`
1. Freeze promotion immediately (do not increase canary percentage).
2. Keep serving from current known-safe traffic split.
3. Investigate causes using `rollout_guard_offline` reasons and `sli_report` deltas.
4. Fix candidate/configuration, regenerate all four inputs, and re-evaluate.
5. If hold persists beyond the team-defined timeout, escalate incident ownership.
6. Environment execution examples:
   - Unit/HA: keep current `LWC_CANARY_PERCENT` unchanged.
   - K8s: pause rollout with `kubectl rollout pause deployment/<name> -n <namespace>`.

### `ROLLBACK`
1. Stop rollout and declare rollback event.
2. Route traffic away from candidate:
  - Unit/HA: set rollout to stable configuration (for example, canary disabled and stable adapter path only).
  - K8s: rollback Deployment/ReplicaSet to last known good revision.
3. Preserve failed-candidate evidence (all four inputs and rollout metadata).
4. Confirm stabilization by re-running all four inputs on the restored stable revision.
5. Keep candidate blocked until root cause and corrective action are reviewed.
6. Environment execution examples:
   - Unit/HA: set `LWC_ROLLOUT_MODE=full` and `LWC_CANARY_PERCENT=0` on the stable release artifact.
   - K8s: `kubectl rollout undo deployment/<name> -n <namespace>` then `kubectl rollout status deployment/<name> -n <namespace>`.

## Evidence to Store Per Decision
- Candidate revision or image tag.
- Audit window used for evaluation.
- Raw outputs from:
  - `sli_report`
  - `rollout_guard_offline`
  - `sli_gate_offline`
  - `audit_integrity_gate_offline`
- Final decision and operator timestamp.

Without this evidence set, promotion is not complete.
