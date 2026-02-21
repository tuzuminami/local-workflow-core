# OSS Release Checklist

Use this checklist immediately before OSS publication (release/tag).

## Release Metadata
- Release candidate:
- Target tag:
- Release date:
- Release owner:
- OSPO reviewer:

## Pre-release Gates

### 1. License Gate
- [ ] `LICENSE` exists and matches intended outbound license.
- [ ] Source headers/license references are consistent with `LICENSE`.
- [ ] Any dual-license or exception text is reviewed and approved.

### 2. NOTICE Gate
- [ ] `NOTICE` exists and reflects current required attribution.
- [ ] Notice text is complete for all shipped artifacts.
- [ ] NOTICE changes are reviewed for legal wording integrity.

### 3. THIRD_PARTY_NOTICES Gate
- [ ] `THIRD_PARTY_NOTICES.md` exists and follows the entry format.
- [ ] Entries are updated for all current dependencies.
- [ ] Entries reconcile with `sbom.json` and dependency manifests.

### 4. SECURITY Gate
- [ ] `SECURITY.md` contact/reporting process is current.
- [ ] Vulnerability scan status is reviewed and critical issues are resolved/accepted.
- [ ] Sensitive data/secrets checks are clean for release artifacts.

### 5. GOVERNANCE Gate
- [ ] `GOVERNANCE.md` is present and aligned with current maintainer model.
- [ ] `CODE_OF_CONDUCT.md` and `CONTRIBUTING.md` are present and current.
- [ ] Ownership and escalation paths are explicit.

### 6. RELEASING Gate
- [ ] `RELEASING.md` steps are current and executable.
- [ ] Version/changelog (`CHANGELOG.md`) is updated for the target release.
- [ ] Tag naming and release artifact process are confirmed.

### 7. SBOM Gate
- [ ] `sbom.json` is regenerated or validated for this release candidate.
- [ ] SBOM format and required fields pass validation.
- [ ] SBOM dependency set matches released artifacts.

### 8. SLI Gate
- [ ] SLI definitions are documented and current (for this repo, see `docs/PRODUCT_METRICS.md`).
- [ ] Baseline/target values are reviewed and attached to release notes.
- [ ] Any SLI exceptions are documented with owner and expiry.

### 9. Audit Integrity Gate
- [ ] Release decisions (who/when/what) are traceable in immutable audit records.
- [ ] Artifact provenance (inputs, build identity, outputs) is recorded.
- [ ] No unresolved audit trail gaps remain for this release.

### 10. Checksum Gate
- [ ] `examples/checksum_manifest.json` is updated for tracked files.
- [ ] Run checksum gate:
  - `PYTHONPATH=src python3 scripts/checksum_gate_offline.py --file README.md --file Makefile --file pyproject.toml --manifest examples/checksum_manifest.json`
- [ ] Result is `CHECKSUM_GATE_PASSED`.

## Sign-off
- [ ] Engineering owner approval
- [ ] Security approval
- [ ] OSPO/legal approval
- [ ] Release manager approval
