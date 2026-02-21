"""Offline unittest for SBOM generation and gate checks."""

from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import types
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"


def _ensure_tomli_shim_for_py310() -> None:
    if importlib.util.find_spec("tomllib") is not None:
        return
    if importlib.util.find_spec("tomli") is not None:
        return

    class _TomlDecodeError(ValueError):
        pass

    def _parse_value(raw_value: str) -> object:
        raw = raw_value.strip()
        if not raw:
            raise _TomlDecodeError("empty value")
        if raw.startswith('"') or raw.startswith("["):
            try:
                return ast.literal_eval(raw)
            except (SyntaxError, ValueError) as exc:
                raise _TomlDecodeError(str(exc)) from exc
        raise _TomlDecodeError(f"unsupported value syntax: {raw}")

    def _parse_toml(text: str) -> dict[str, object]:
        data: dict[str, object] = {}
        current: dict[str, object] = data
        lines = text.splitlines()
        index = 0
        while index < len(lines):
            raw_line = lines[index]
            index += 1
            line = raw_line.strip()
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
                    next_line = lines[index].strip()
                    index += 1
                    value_lines.append(next_line)
                    balance += next_line.count("[") - next_line.count("]")
                if balance != 0:
                    raise _TomlDecodeError(f"unterminated array for key: {key}")
                value = "\n".join(value_lines)

            current[key] = _parse_value(value)

        return data

    tomli_shim = types.ModuleType("tomli")
    tomli_shim.TOMLDecodeError = _TomlDecodeError

    def _load(handle) -> dict[str, object]:
        raw = handle.read()
        text = raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else str(raw)
        return _parse_toml(text)

    tomli_shim.load = _load
    sys.modules["tomli"] = tomli_shim


def _load_script_module(script_name: str, module_name: str):
    script_path = SCRIPTS_DIR / script_name
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load module from {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_ensure_tomli_shim_for_py310()

generate_sbom_offline = _load_script_module(
    script_name="generate_sbom_offline.py",
    module_name="generate_sbom_offline",
)
sbom_gate_offline = _load_script_module(
    script_name="sbom_gate_offline.py",
    module_name="sbom_gate_offline",
)


def _sample_pyproject() -> str:
    return """
[project]
name = "sample-app"
version = "1.2.3"
dependencies = [
  "fastapi>=0.110.0,<1.0.0",
  "pydantic>=2.5.0,<3.0.0",
]

[project.optional-dependencies]
dev = [
  "pytest>=8.0.0,<9.0.0",
]
""".strip()


class TestGenerateSbomOffline(unittest.TestCase):
    def test_generate_and_write_sbom_json(self) -> None:
        with TemporaryDirectory() as td:
            temp_dir = Path(td)
            pyproject_path = temp_dir / "pyproject.toml"
            output_path = temp_dir / "sbom.json"
            pyproject_path.write_text(_sample_pyproject(), encoding="utf-8")

            sbom = generate_sbom_offline.generate_sbom(pyproject_path=pyproject_path)
            generate_sbom_offline.write_sbom(sbom=sbom, output_path=output_path)

            self.assertTrue(output_path.exists())
            loaded = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(loaded["project"]["name"], "sample-app")
            self.assertEqual(loaded["project"]["version"], "1.2.3")
            self.assertEqual(len(loaded["dependencies"]), 3)

            dependency_names = {dep["name"] for dep in loaded["dependencies"]}
            self.assertSetEqual(dependency_names, {"fastapi", "pydantic", "pytest"})

    def test_generated_sbom_passes_gate(self) -> None:
        with TemporaryDirectory() as td:
            pyproject_path = Path(td) / "pyproject.toml"
            pyproject_path.write_text(_sample_pyproject(), encoding="utf-8")
            sbom = generate_sbom_offline.generate_sbom(pyproject_path=pyproject_path)

            ok, errors = sbom_gate_offline.run_checks(sbom=sbom)
            self.assertTrue(ok)
            self.assertEqual(errors, [])

    def test_generate_sbom_raises_when_project_name_missing(self) -> None:
        with TemporaryDirectory() as td:
            pyproject_path = Path(td) / "pyproject.toml"
            pyproject_path.write_text(
                """
[project]
version = "1.2.3"
dependencies = ["fastapi>=0.110.0,<1.0.0"]
""".strip(),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "project.name is required"):
                generate_sbom_offline.generate_sbom(pyproject_path=pyproject_path)

    def test_generate_sbom_raises_when_project_version_missing(self) -> None:
        with TemporaryDirectory() as td:
            pyproject_path = Path(td) / "pyproject.toml"
            pyproject_path.write_text(
                """
[project]
name = "sample-app"
dependencies = ["fastapi>=0.110.0,<1.0.0"]
""".strip(),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "project.version is required"):
                generate_sbom_offline.generate_sbom(pyproject_path=pyproject_path)


class TestSbomGateOffline(unittest.TestCase):
    def test_gate_fails_when_required_field_missing(self) -> None:
        invalid_sbom = {
            "sbom_format": "local-workflow-core.offline",
            "sbom_version": "1.0",
            "metadata": {"generated_at": "2026-01-01T00:00:00Z"},
            "dependencies": [{"name": "fastapi", "requirement": "fastapi>=0.1"}],
        }

        ok, errors = sbom_gate_offline.run_checks(sbom=invalid_sbom)
        self.assertFalse(ok)
        self.assertTrue(any("project" in err for err in errors))

    def test_gate_fails_when_dependencies_empty(self) -> None:
        invalid_sbom = {
            "sbom_format": "local-workflow-core.offline",
            "sbom_version": "1.0",
            "metadata": {"generated_at": "2026-01-01T00:00:00Z"},
            "project": {"name": "sample-app", "version": "1.2.3"},
            "dependencies": [],
        }

        ok, errors = sbom_gate_offline.run_checks(sbom=invalid_sbom)
        self.assertFalse(ok)
        self.assertTrue(any("must not be empty" in err for err in errors))


if __name__ == "__main__":
    unittest.main(verbosity=2)
