"""Offline checksum gate for local supply-chain integrity checks."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", dest="files", action="append", required=True)
    parser.add_argument("--manifest")
    return parser.parse_args(argv)


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8192), b""):
            digest.update(chunk)
    return digest.hexdigest()


def calculate_checksums(file_paths: list[str]) -> dict[str, str]:
    checksums: dict[str, str] = {}
    for raw_path in file_paths:
        checksums[raw_path] = compute_sha256(Path(raw_path))
    return checksums


def load_manifest(manifest_path: Path) -> dict[str, str]:
    with manifest_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    if not isinstance(data, dict):
        raise ValueError("manifest root must be a JSON object")

    manifest: dict[str, str] = {}
    for key, value in data.items():
        if not isinstance(key, str):
            raise ValueError("manifest keys must be strings")
        if not isinstance(value, str):
            raise ValueError(f"manifest checksum must be a string: {key}")
        manifest[key] = value

    return manifest


def compare_checksums(
    computed: dict[str, str],
    manifest: dict[str, str],
) -> list[str]:
    errors: list[str] = []

    computed_keys = set(computed)
    manifest_keys = set(manifest)

    for missing_path in sorted(computed_keys - manifest_keys):
        errors.append(f"manifest missing entry: {missing_path}")

    for unexpected_path in sorted(manifest_keys - computed_keys):
        errors.append(f"manifest has unexpected entry: {unexpected_path}")

    for path in sorted(computed_keys & manifest_keys):
        if computed[path] != manifest[path]:
            errors.append(
                "sha256 mismatch for "
                f"{path}: manifest={manifest[path]} computed={computed[path]}"
            )

    return errors


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        computed = calculate_checksums(file_paths=args.files)
    except (FileNotFoundError, OSError) as exc:
        print("CHECKSUM_GATE_FAILED")
        print(f"- failed to compute checksum: {exc}")
        return 1

    if args.manifest is None:
        print("CHECKSUM_MANIFEST")
        print(json.dumps(computed, indent=2, sort_keys=True))
        return 0

    try:
        manifest = load_manifest(Path(args.manifest))
    except (FileNotFoundError, OSError, ValueError, json.JSONDecodeError) as exc:
        print("CHECKSUM_GATE_FAILED")
        print(f"- failed to read manifest: {exc}")
        return 1

    errors = compare_checksums(computed=computed, manifest=manifest)
    if errors:
        print("CHECKSUM_GATE_FAILED")
        for error in errors:
            print(f"- {error}")
        return 1

    print("CHECKSUM_GATE_PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
