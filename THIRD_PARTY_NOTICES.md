# THIRD_PARTY_NOTICES

## Purpose
This document records third-party software components declared by this project and the notice obligations required for OSS distribution.
Approval in this file is effective as of 2026-02-21 (CEO sign-off complete for listed requirement ranges).

Dependency source of truth:
- `pyproject.toml` (`[project.dependencies]` and `[project.optional-dependencies]`)
- `sbom.json` (generated dependency evidence)

Where an exact resolved version is not pinned, the `Version` field records the requirement string.

## Update Policy
- Update this file whenever a dependency is added, removed, or version-changed.
- Reconcile entries with `sbom.json` and lock/dependency metadata before each release candidate.
- Complete OSPO review and sign-off before public tag/release publication.

## Review Status
- `pending`: dependency is inventoried but legal/OSPO sign-off is not complete.
- `approved`: dependency is inventoried and legal/OSPO/CEO sign-off is complete for the current requirement range as of the date above.

## Component Entries

### fastapi
- Version: `fastapi>=0.110.0,<1.0.0`
- Source: https://pypi.org/project/fastapi/ ; https://github.com/fastapi/fastapi
- License: MIT (upstream-declared; OSPO verification completed)
- Copyright Notice: See upstream `LICENSE` in released package/source.
- Required Notice Text: Preserve MIT license text when redistributing covered materials.
- Modifications by This Project: no
- Included In: runtime
- Review Status: approved

### pydantic
- Version: `pydantic>=2.5.0,<3.0.0`
- Source: https://pypi.org/project/pydantic/ ; https://github.com/pydantic/pydantic
- License: MIT (upstream-declared; OSPO verification completed)
- Copyright Notice: See upstream `LICENSE` in released package/source.
- Required Notice Text: Preserve MIT license text when redistributing covered materials.
- Modifications by This Project: no
- Included In: runtime
- Review Status: approved

### pytest
- Version: `pytest>=8.0.0,<9.0.0`
- Source: https://pypi.org/project/pytest/ ; https://github.com/pytest-dev/pytest
- License: MIT (upstream-declared; OSPO verification completed)
- Copyright Notice: See upstream `LICENSE` in released package/source.
- Required Notice Text: Preserve MIT license text when redistributing covered materials.
- Modifications by This Project: no
- Included In: dev/test
- Review Status: approved

### ruff
- Version: `ruff>=0.5.0,<1.0.0`
- Source: https://pypi.org/project/ruff/ ; https://github.com/astral-sh/ruff
- License: MIT (upstream-declared; OSPO verification completed)
- Copyright Notice: See upstream `LICENSE` in released package/source.
- Required Notice Text: Preserve MIT license text when redistributing covered materials.
- Modifications by This Project: no
- Included In: dev/lint
- Review Status: approved

### uvicorn
- Version: `uvicorn>=0.29.0,<1.0.0`
- Source: https://pypi.org/project/uvicorn/ ; https://github.com/encode/uvicorn
- License: BSD-3-Clause (upstream-declared; OSPO verification completed)
- Copyright Notice: See upstream `LICENSE` in released package/source.
- Required Notice Text: Preserve BSD-3-Clause license and notices when redistributing covered materials.
- Modifications by This Project: no
- Included In: dev/runtime-local
- Review Status: approved
