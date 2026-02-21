# ADR-004: Rollout with Shadow, Canary, and Rollback

## Status
Accepted

## Context
Integration and transformation changes can cause silent business regressions. The platform needs a safe progression model that supports observation, limited exposure, and fast recovery.

## Decision
Standardize rollout modes per route/task:
- `shadow`: execute primary and candidate paths, compare outputs, no production writes from candidate,
- `canary`: route a deterministic subset of traffic to candidate,
- `full`: route all traffic to primary selected path.
Define rollback as an explicit, automatable transition triggered by guard or SLI gate failures.

## Consequences
- Change risk is reduced through measurable staged exposure.
- Diff/audit evidence is produced before full adoption.
- Operational complexity increases because multiple paths may run in parallel.

## Alternatives
- Big-bang cutover: rejected due to high blast radius.
- Manual canary without deterministic routing policy: rejected due to poor reproducibility and weak incident analysis.

