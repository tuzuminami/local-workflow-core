"""Offline gate checks for generated SBOM JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any


REQUIRED_TOP_LEVEL_FIELDS = [
    "sbom_format",
    "sbom_version",
    "metadata",
    "project",
    "dependencies",
]
REQUIRED_PROJECT_FIELDS = ["name", "version"]
REQUIRED_DEPENDENCY_FIELDS = ["name", "requirement"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sbom", default="sbom.json")
    return parser.parse_args()


def load_sbom(sbom_path: Path) -> dict[str, Any]:
    with sbom_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("SBOM root must be a JSON object")
    return data


def run_checks(sbom: dict[str, Any]) -> tuple[bool, list[str]]:
    errors: list[str] = []

    for field in REQUIRED_TOP_LEVEL_FIELDS:
        if field not in sbom:
            errors.append(f"missing required field: {field}")
            continue
        if sbom[field] in ("", None, {}, []):
            errors.append(f"required field is empty: {field}")

    project = sbom.get("project")
    if isinstance(project, dict):
        for field in REQUIRED_PROJECT_FIELDS:
            value = project.get(field, "")
            if not isinstance(value, str) or not value.strip():
                errors.append(f"project.{field} is required")
    elif "project" in sbom:
        errors.append("field `project` must be an object")

    dependencies = sbom.get("dependencies")
    if isinstance(dependencies, list):
        if not dependencies:
            errors.append("dependencies list must not be empty")
        for index, dependency in enumerate(dependencies):
            if not isinstance(dependency, dict):
                errors.append(f"dependency[{index}] must be an object")
                continue
            for field in REQUIRED_DEPENDENCY_FIELDS:
                value = dependency.get(field, "")
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"dependency[{index}].{field} is required")
    elif "dependencies" in sbom:
        errors.append("field `dependencies` must be a list")

    return (len(errors) == 0), errors


def main() -> int:
    args = parse_args()
    sbom_path = Path(args.sbom)

    try:
        sbom = load_sbom(sbom_path=sbom_path)
    except (FileNotFoundError, OSError, ValueError, json.JSONDecodeError) as exc:
        print("SBOM_GATE_FAILED")
        print(f"- {exc}")
        return 1

    ok, errors = run_checks(sbom=sbom)
    if not ok:
        print("SBOM_GATE_FAILED")
        for err in errors:
            print(f"- {err}")
        return 1

    print("SBOM_GATE_PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
