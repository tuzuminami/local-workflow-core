"""Offline unittest for checksum gate script."""

from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from contextlib import redirect_stdout


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"


def _load_script_module(script_name: str, module_name: str):
    script_path = SCRIPTS_DIR / script_name
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load module from {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checksum_gate_offline = _load_script_module(
    script_name="checksum_gate_offline.py",
    module_name="checksum_gate_offline",
)


def _run_main(argv: list[str]) -> tuple[int, str]:
    stdout = io.StringIO()
    with redirect_stdout(stdout):
        rc = checksum_gate_offline.main(argv)
    return rc, stdout.getvalue()


class TestChecksumGateOffline(unittest.TestCase):
    def test_compute_sha256_known_value(self) -> None:
        with TemporaryDirectory() as td:
            target = Path(td) / "sample.txt"
            target.write_text("abc", encoding="utf-8")

            digest = checksum_gate_offline.compute_sha256(target)
            self.assertEqual(
                digest,
                "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
            )

    def test_main_without_manifest_prints_checksum_manifest(self) -> None:
        with TemporaryDirectory() as td:
            file_a = Path(td) / "a.txt"
            file_b = Path(td) / "b.txt"
            file_a.write_text("alpha", encoding="utf-8")
            file_b.write_text("beta", encoding="utf-8")

            rc, output = _run_main(["--file", str(file_a), "--file", str(file_b)])

            self.assertEqual(rc, 0)
            lines = output.splitlines()
            self.assertGreaterEqual(len(lines), 2)
            self.assertEqual(lines[0], "CHECKSUM_MANIFEST")

            manifest = json.loads("\n".join(lines[1:]))
            self.assertCountEqual(manifest.keys(), [str(file_a), str(file_b)])
            self.assertEqual(manifest[str(file_a)], checksum_gate_offline.compute_sha256(file_a))
            self.assertEqual(manifest[str(file_b)], checksum_gate_offline.compute_sha256(file_b))

    def test_main_with_manifest_passes_when_all_checksums_match(self) -> None:
        with TemporaryDirectory() as td:
            file_a = Path(td) / "a.txt"
            file_b = Path(td) / "b.txt"
            manifest_path = Path(td) / "manifest.json"
            file_a.write_text("alpha", encoding="utf-8")
            file_b.write_text("beta", encoding="utf-8")

            checksums = checksum_gate_offline.calculate_checksums(
                [str(file_a), str(file_b)]
            )
            manifest_path.write_text(
                json.dumps(checksums, indent=2, sort_keys=True),
                encoding="utf-8",
            )

            rc, output = _run_main(
                [
                    "--file",
                    str(file_a),
                    "--file",
                    str(file_b),
                    "--manifest",
                    str(manifest_path),
                ]
            )

            self.assertEqual(rc, 0)
            self.assertIn("CHECKSUM_GATE_PASSED", output)

    def test_main_with_manifest_fails_on_mismatch(self) -> None:
        with TemporaryDirectory() as td:
            file_a = Path(td) / "a.txt"
            manifest_path = Path(td) / "manifest.json"
            file_a.write_text("alpha", encoding="utf-8")

            checksums = checksum_gate_offline.calculate_checksums([str(file_a)])
            checksums[str(file_a)] = "0" * 64
            manifest_path.write_text(
                json.dumps(checksums, indent=2, sort_keys=True),
                encoding="utf-8",
            )

            rc, output = _run_main(
                ["--file", str(file_a), "--manifest", str(manifest_path)]
            )

            self.assertEqual(rc, 1)
            self.assertIn("CHECKSUM_GATE_FAILED", output)
            self.assertIn("sha256 mismatch", output)

    def test_main_with_manifest_fails_on_missing_entry(self) -> None:
        with TemporaryDirectory() as td:
            file_a = Path(td) / "a.txt"
            file_b = Path(td) / "b.txt"
            manifest_path = Path(td) / "manifest.json"
            file_a.write_text("alpha", encoding="utf-8")
            file_b.write_text("beta", encoding="utf-8")

            checksums = checksum_gate_offline.calculate_checksums([str(file_a), str(file_b)])
            checksums.pop(str(file_b))
            manifest_path.write_text(
                json.dumps(checksums, indent=2, sort_keys=True),
                encoding="utf-8",
            )

            rc, output = _run_main(
                [
                    "--file",
                    str(file_a),
                    "--file",
                    str(file_b),
                    "--manifest",
                    str(manifest_path),
                ]
            )

            self.assertEqual(rc, 1)
            self.assertIn("CHECKSUM_GATE_FAILED", output)
            self.assertIn("manifest missing entry", output)

    def test_main_with_manifest_fails_on_unexpected_entry(self) -> None:
        with TemporaryDirectory() as td:
            file_a = Path(td) / "a.txt"
            manifest_path = Path(td) / "manifest.json"
            file_a.write_text("alpha", encoding="utf-8")

            checksums = checksum_gate_offline.calculate_checksums([str(file_a)])
            checksums[str(Path(td) / "unexpected.txt")] = "f" * 64
            manifest_path.write_text(
                json.dumps(checksums, indent=2, sort_keys=True),
                encoding="utf-8",
            )

            rc, output = _run_main(
                ["--file", str(file_a), "--manifest", str(manifest_path)]
            )

            self.assertEqual(rc, 1)
            self.assertIn("CHECKSUM_GATE_FAILED", output)
            self.assertIn("manifest has unexpected entry", output)


if __name__ == "__main__":
    unittest.main(verbosity=2)
