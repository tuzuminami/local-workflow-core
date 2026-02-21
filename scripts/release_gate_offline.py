"""Offline release gate checks without external dependencies."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


REQUIRED_FILES = [
    "LICENSE",
    "NOTICE",
    "README.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "GOVERNANCE.md",
    "RELEASING.md",
    "CODE_OF_CONDUCT.md",
    "CHANGELOG.md",
]


def run_checks(repo_root: Path, critical: int, high: int) -> tuple[bool, list[str]]:
    errors: list[str] = []
    for rel in REQUIRED_FILES:
        if not (repo_root / rel).exists():
            errors.append(f"missing required file: {rel}")
    if critical != 0:
        errors.append(f"critical vulnerabilities must be 0, got {critical}")
    if high != 0:
        errors.append(f"high vulnerabilities must be 0, got {high}")
    return (len(errors) == 0), errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--critical", type=int, default=0)
    parser.add_argument("--high", type=int, default=0)
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    ok, errors = run_checks(repo_root=repo_root, critical=args.critical, high=args.high)
    if not ok:
        print("RELEASE_GATE_FAILED")
        for err in errors:
            print(f"- {err}")
        return 1
    print("RELEASE_GATE_PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())

