# ADR-006: Offline Gates and Release

## Status
Accepted

## Context
Release confidence cannot depend on external network services in all environments. The project needs an offline-capable governance path that validates security, rollout safety, and service quality before release promotion.

## Decision
Adopt mandatory offline release gates with evidence:
1. `sbom-offline`
2. `sbom-gate-offline`
3. `rollout-guard-offline`
4. `sli-history-offline`
5. `sli-gate-offline`
6. `gate-offline`

A release candidate is promotable only when all required offline gates pass and evidence artifacts are available for audit review.

## Consequences
- Release decisions remain possible in isolated or degraded network conditions.
- Governance becomes consistent with local-first control-plane operation.
- Initial release throughput may be slower due to stricter gate discipline.

## Alternatives
- Online-only gates: rejected due to fragility during outages and disconnected environments.
- Informal manual checklist: rejected due to inconsistent enforcement and weak audit evidence.

