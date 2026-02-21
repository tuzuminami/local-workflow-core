# ADR-003: Canonical Schema Policy

## Status
Accepted

## Context
Workflow inputs arrive from heterogeneous systems with different field names, types, and quality. Orchestration reliability requires a single normalized contract before business rules execute.

## Decision
Adopt a canonical schema policy:
- all inbound payloads are transformed to a versioned canonical schema before orchestration,
- validation is strict by default (required fields, type checks, enum constraints),
- schema changes follow additive-first evolution with explicit version notes.

## Consequences
- Workflow behavior becomes deterministic across adapters.
- Transformation failures are surfaced early and are auditable.
- Schema governance overhead increases as new domains are added.

## Alternatives
- Per-adapter bespoke payload handling in each workflow: rejected due to duplicated logic and inconsistent behavior.
- Fully dynamic schema at runtime: rejected due to weak guarantees for compliance and auditability.

