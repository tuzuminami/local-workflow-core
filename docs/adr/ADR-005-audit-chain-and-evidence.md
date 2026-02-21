# ADR-005: Audit Chain and Evidence

## Status
Accepted

## Context
Business workflow execution must be explainable and reviewable for operations and compliance. Simple mutable logs are insufficient for proving execution integrity.

## Decision
Use an append-only audit chain for every run:
- each event stores hashes of key inputs/outputs and links to the previous event hash,
- orchestration, transformation, and rollout decisions emit auditable events,
- release and gate outputs are preserved as evidence artifacts tied to run identifiers.

## Consequences
- Tampering becomes detectable and traceability improves.
- Post-incident and compliance reviews are faster with structured evidence.
- Storage and retention management requirements increase.

## Alternatives
- Standard mutable application logs only: rejected due to weak integrity guarantees.
- External SIEM-only evidence model: rejected because core audit semantics must remain available offline.

