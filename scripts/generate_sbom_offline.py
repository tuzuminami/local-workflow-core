"""Generate an offline SBOM JSON from pyproject.toml."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]


DEPENDENCY_NAME_PATTERN = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pyproject", default="pyproject.toml")
    parser.add_argument("--output", default="sbom.json")
    return parser.parse_args()


def _extract_dependency_name(requirement: str) -> str:
    match = DEPENDENCY_NAME_PATTERN.match(requirement.strip())
    if match:
        return match.group(1).lower()
    return requirement.strip().lower()


def _to_string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    values: list[str] = []
    for item in value:
        requirement = str(item).strip()
        if requirement:
            values.append(requirement)
    return values


def collect_dependencies(project_table: dict[str, Any]) -> list[dict[str, str]]:
    dependencies: list[dict[str, str]] = []

    for requirement in _to_string_list(project_table.get("dependencies", [])):
        dependencies.append(
            {
                "name": _extract_dependency_name(requirement),
                "requirement": requirement,
                "group": "default",
            }
        )

    optional_dependencies = project_table.get("optional-dependencies", {})
    if isinstance(optional_dependencies, dict):
        for group in sorted(optional_dependencies):
            for requirement in _to_string_list(optional_dependencies[group]):
                dependencies.append(
                    {
                        "name": _extract_dependency_name(requirement),
                        "requirement": requirement,
                        "group": str(group),
                    }
                )

    dependencies.sort(key=lambda dep: (dep["group"], dep["name"], dep["requirement"]))
    return dependencies


def build_sbom(pyproject_data: dict[str, Any], source_path: Path) -> dict[str, Any]:
    project_table = pyproject_data.get("project")
    if not isinstance(project_table, dict):
        raise ValueError("missing [project] section in pyproject.toml")

    project_name = str(project_table.get("name", "")).strip()
    project_version = str(project_table.get("version", "")).strip()
    if not project_name:
        raise ValueError("project.name is required")
    if not project_version:
        raise ValueError("project.version is required")

    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )

    return {
        "sbom_format": "local-workflow-core.offline",
        "sbom_version": "1.0",
        "metadata": {
            "generated_at": generated_at,
            "generated_by": "scripts/generate_sbom_offline.py",
            "source_file": str(source_path.resolve()),
        },
        "project": {
            "name": project_name,
            "version": project_version,
            "description": str(project_table.get("description", "")).strip(),
            "requires_python": str(project_table.get("requires-python", "")).strip(),
        },
        "dependencies": collect_dependencies(project_table),
    }


def generate_sbom(pyproject_path: Path) -> dict[str, Any]:
    with pyproject_path.open("rb") as handle:
        pyproject_data = tomllib.load(handle)
    return build_sbom(pyproject_data=pyproject_data, source_path=pyproject_path)


def write_sbom(sbom: dict[str, Any], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(sbom, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def main() -> int:
    args = parse_args()
    pyproject_path = Path(args.pyproject)
    output_path = Path(args.output)
    try:
        sbom = generate_sbom(pyproject_path=pyproject_path)
        write_sbom(sbom=sbom, output_path=output_path)
    except (FileNotFoundError, ValueError, OSError, tomllib.TOMLDecodeError) as exc:
        print("SBOM_GENERATION_FAILED")
        print(f"- {exc}")
        return 1

    print(f"SBOM_GENERATED: {output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
