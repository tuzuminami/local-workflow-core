"""Generate an offline SBOM JSON from pyproject.toml."""

from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from typing import Any
import types

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    try:
        import tomli as tomllib  # type: ignore[no-redef]
    except ModuleNotFoundError:  # pragma: no cover
        class _TomlDecodeError(ValueError):
            pass

        def _strip_inline_comment(text: str) -> str:
            quote: str | None = None
            escaped = False
            for index, ch in enumerate(text):
                if quote is None:
                    if ch in ('"', "'"):
                        quote = ch
                    elif ch == "#":
                        return text[:index].rstrip()
                else:
                    if escaped:
                        escaped = False
                    elif ch == "\\" and quote == '"':
                        escaped = True
                    elif ch == quote:
                        quote = None
            return text

        def _split_top_level(text: str, separator: str) -> list[str]:
            parts: list[str] = []
            buf: list[str] = []
            quote: str | None = None
            escaped = False
            bracket_depth = 0
            brace_depth = 0

            for ch in text:
                if quote is None:
                    if ch in ('"', "'"):
                        quote = ch
                    elif ch == "[":
                        bracket_depth += 1
                    elif ch == "]":
                        bracket_depth = max(0, bracket_depth - 1)
                    elif ch == "{":
                        brace_depth += 1
                    elif ch == "}":
                        brace_depth = max(0, brace_depth - 1)
                    elif (
                        ch == separator
                        and bracket_depth == 0
                        and brace_depth == 0
                    ):
                        part = "".join(buf).strip()
                        if part:
                            parts.append(part)
                        buf = []
                        continue
                else:
                    if escaped:
                        escaped = False
                    elif ch == "\\" and quote == '"':
                        escaped = True
                    elif ch == quote:
                        quote = None
                buf.append(ch)

            tail = "".join(buf).strip()
            if tail:
                parts.append(tail)
            return parts

        def _split_on_top_level_equals(text: str) -> tuple[str, str]:
            quote: str | None = None
            escaped = False
            bracket_depth = 0
            brace_depth = 0
            for index, ch in enumerate(text):
                if quote is None:
                    if ch in ('"', "'"):
                        quote = ch
                    elif ch == "[":
                        bracket_depth += 1
                    elif ch == "]":
                        bracket_depth = max(0, bracket_depth - 1)
                    elif ch == "{":
                        brace_depth += 1
                    elif ch == "}":
                        brace_depth = max(0, brace_depth - 1)
                    elif ch == "=" and bracket_depth == 0 and brace_depth == 0:
                        return text[:index].strip(), text[index + 1 :].strip()
                else:
                    if escaped:
                        escaped = False
                    elif ch == "\\" and quote == '"':
                        escaped = True
                    elif ch == quote:
                        quote = None
            raise _TomlDecodeError(f"invalid inline table entry: {text}")

        def _parse_inline_table(raw_value: str) -> dict[str, object]:
            raw = raw_value.strip()
            if not (raw.startswith("{") and raw.endswith("}")):
                raise _TomlDecodeError(f"invalid inline table: {raw}")
            inner = raw[1:-1].strip()
            if not inner:
                return {}
            result: dict[str, object] = {}
            for entry in _split_top_level(inner, ","):
                key_raw, value_raw = _split_on_top_level_equals(entry)
                if not key_raw:
                    raise _TomlDecodeError(f"empty inline table key: {raw}")
                if key_raw.startswith('"') or key_raw.startswith("'"):
                    try:
                        key = str(ast.literal_eval(key_raw))
                    except (SyntaxError, ValueError) as exc:
                        raise _TomlDecodeError(str(exc)) from exc
                else:
                    key = key_raw
                result[key] = _parse_value(value_raw)
            return result

        def _parse_array(raw_value: str) -> list[object]:
            raw = raw_value.strip()
            if not (raw.startswith("[") and raw.endswith("]")):
                raise _TomlDecodeError(f"invalid array: {raw}")
            inner = raw[1:-1].strip()
            if not inner:
                return []
            items: list[object] = []
            for item in _split_top_level(inner, ","):
                if item:
                    items.append(_parse_value(item))
            return items

        def _parse_value(raw_value: str) -> object:
            raw = raw_value.strip()
            if not raw:
                raise _TomlDecodeError("empty value")
            if raw.startswith('"') or raw.startswith("'"):
                try:
                    return ast.literal_eval(raw)
                except (SyntaxError, ValueError) as exc:
                    raise _TomlDecodeError(str(exc)) from exc
            if raw.startswith("{"):
                return _parse_inline_table(raw)
            if raw.startswith("["):
                return _parse_array(raw)
            if raw in {"true", "false"}:
                return raw == "true"
            if re.fullmatch(r"[+-]?\d+", raw):
                return int(raw)
            if re.fullmatch(r"[+-]?\d+\.\d+", raw):
                return float(raw)
            raise _TomlDecodeError(f"unsupported value syntax: {raw}")

        def _parse_toml(text: str) -> dict[str, object]:
            data: dict[str, object] = {}
            current: dict[str, object] = data
            lines = text.splitlines()
            index = 0
            while index < len(lines):
                raw_line = lines[index]
                index += 1
                line = _strip_inline_comment(raw_line).strip()
                if not line or line.startswith("#"):
                    continue

                if line.startswith("[") and line.endswith("]"):
                    section = line[1:-1].strip()
                    if not section:
                        raise _TomlDecodeError("empty table name")
                    current = data
                    for key in section.split("."):
                        key = key.strip()
                        if not key:
                            raise _TomlDecodeError("invalid table path")
                        child = current.get(key)
                        if child is None:
                            child = {}
                            current[key] = child
                        if not isinstance(child, dict):
                            raise _TomlDecodeError(f"table conflict: {section}")
                        current = child
                    continue

                if "=" not in line:
                    raise _TomlDecodeError(f"invalid statement: {line}")
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip()
                if not key:
                    raise _TomlDecodeError("empty key")
                if not value:
                    raise _TomlDecodeError(f"empty value for key: {key}")

                if value.startswith("["):
                    balance = value.count("[") - value.count("]")
                    value_lines = [value]
                    while balance > 0 and index < len(lines):
                        next_line = _strip_inline_comment(lines[index]).strip()
                        index += 1
                        value_lines.append(next_line)
                        balance += next_line.count("[") - next_line.count("]")
                    if balance != 0:
                        raise _TomlDecodeError(f"unterminated array for key: {key}")
                    value = "\n".join(value_lines)
                elif value.startswith("{"):
                    balance = value.count("{") - value.count("}")
                    value_lines = [value]
                    while balance > 0 and index < len(lines):
                        next_line = _strip_inline_comment(lines[index]).strip()
                        index += 1
                        value_lines.append(next_line)
                        balance += next_line.count("{") - next_line.count("}")
                    if balance != 0:
                        raise _TomlDecodeError(f"unterminated inline table for key: {key}")
                    value = " ".join(value_lines)

                current[key] = _parse_value(value)

            return data

        tomllib = types.SimpleNamespace()  # type: ignore[assignment]
        tomllib.TOMLDecodeError = _TomlDecodeError

        def _load(handle) -> dict[str, object]:
            raw = handle.read()
            text = raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else str(raw)
            return _parse_toml(text)

        tomllib.load = _load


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
