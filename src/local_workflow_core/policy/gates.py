"""Release gate primitives."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GateResult:
    gate: str
    passed: bool
    message: str


def check_security_gate(critical: int, high: int) -> GateResult:
    if critical == 0 and high == 0:
        return GateResult("security", True, "critical/high vulnerabilities are zero")
    return GateResult("security", False, f"critical={critical}, high={high}")

