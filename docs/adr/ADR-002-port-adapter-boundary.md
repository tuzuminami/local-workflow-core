# ADR-002: Port/Adapter Boundary

## Status
Accepted

## Context
The platform must orchestrate business tasks while supporting multiple data sources and destinations. Without strict boundaries, workflow logic becomes coupled to vendor SDKs and transport details, reducing testability and migration speed.

## Decision
Enforce a port/adapter architecture:
- domain and orchestration layers depend only on ports (stable interfaces),
- adapters implement integration details (ERP, SaaS, CSV, in-memory),
- transform and audit components are invoked through explicit contracts, not direct vendor calls.

## Consequences
- Business orchestration remains stable while adapters change independently.
- Contract testing becomes the primary integration safety mechanism.
- Additional interface design effort is required before shipping new integrations.

## Alternatives
- Direct SDK usage in orchestration code: rejected due to tight coupling and fragile tests.
- Generic plugin hooks without typed port contracts: rejected due to weak compatibility guarantees.

