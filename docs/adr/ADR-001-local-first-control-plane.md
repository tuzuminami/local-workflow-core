# ADR-001: Local-First Control Plane

## Status
Accepted

## Context
This project targets business workflow orchestration with deterministic data transformation and auditable execution. Teams must be able to run the control plane on developer machines, CI, and isolated environments without requiring cloud availability.

## Decision
Use a local-first control plane as the default runtime model. Orchestration, transform, and audit capabilities run from local code, local configuration, and local artifacts first. External systems are accessed only through adapters and are not required for core control-plane operation.

## Consequences
- Core flows can execute offline with predictable behavior.
- Governance and release checks can be validated in the same environment that develops workflows.
- We must maintain local fixtures and operational scripts to prevent drift from production integrations.

## Alternatives
- Cloud-first control plane with local mocks only: rejected due to network dependency and evidence drift.
- Mandatory remote coordinator for every run: rejected because it weakens offline resilience and local reproducibility.
