# Product Metrics

Public-facing minimal KPI definitions for local-workflow-core.

## KPI Catalog

| KPI | Definition | Formula | Data source | Aggregation frequency | Notes |
|---|---|---|---|---|---|
| `lock_in_ratio` | Share of runs that depend on non-portable integration paths. | `lock_in_ratio = vendor_locked_runs / total_runs` | Workflow run logs + adapter metadata (`portable=false`) | Weekly | Keep denominator scope consistent (environment and run type). Exclude test/sandbox runs. |
| `excel_manual_fix_ratio` | Share of input rows that required manual Excel fixes before execution. | `excel_manual_fix_ratio = manually_fixed_rows / total_input_rows` | Ingestion records + manual-fix manifest from Excel handoff | Weekly | Count unique row IDs once per period, even if edited multiple times. |
| `audit_completeness` | Share of completed runs with a complete and verifiable audit trail. | `audit_completeness = complete_audit_runs / completed_runs` | Audit ledger events + chain verification output | Daily (and weekly roll-up) | A run is complete only when required events exist and hash chain validation passes. |
| `lead_time_for_rollout` | Time from approved code change to production rollout completion. | `lead_time_for_rollout = median(rollout_completed_at - change_approved_at)` | PR/merge metadata + release/rollout event log | Per release (and weekly roll-up) | Report in days. Use median to reduce outlier impact. |

## Conventions
- Ratios are reported in the range `[0, 1]`.
- Timestamps must be UTC and ISO 8601.
- Public KPI definitions are stable; implementation details may evolve internally.
