"""Offline rollout guard that evaluates SLI metrics against thresholds."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

GO = "GO"
CANARY_HOLD = "CANARY_HOLD"
ROLLBACK = "ROLLBACK"

_EXIT_CODES = {
    GO: 0,
    CANARY_HOLD: 1,
    ROLLBACK: 2,
}


class InputError(ValueError):
    """Raised when input payloads cannot be loaded or validated."""

    def __init__(
        self,
        message: str,
        *,
        error_type: str = "INVALID_INPUT",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.details = {} if details is None else details


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--sli-json", help="SLI metrics JSON string")
    source.add_argument("--sli-json-path", help="Path to SLI metrics JSON file")
    parser.add_argument("--min-success-rate", type=float, default=0.95)
    parser.add_argument("--max-shadow-mismatch-rate", type=float, default=0.20)
    parser.add_argument("--max-chain-breaks", type=int, default=0)
    parser.add_argument("--output-format", choices=["text", "json"], default="text")
    parser.add_argument("--pretty", action="store_true")
    return parser.parse_args(argv)


def load_sli_metrics(*, sli_json: str | None, sli_json_path: str | None) -> dict[str, Any]:
    if sli_json is not None:
        try:
            payload = json.loads(sli_json)
        except json.JSONDecodeError as exc:
            raise InputError(
                "invalid JSON in --sli-json",
                error_type="SLI_JSON_INVALID_JSON",
                details={"source": "--sli-json", "detail": str(exc)},
            ) from exc
    else:
        if sli_json_path is None:
            raise InputError("one of --sli-json or --sli-json-path is required")
        try:
            content = Path(sli_json_path).read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise InputError(
                "failed to read --sli-json-path",
                error_type="SLI_JSON_PATH_NOT_FOUND",
                details={"path": sli_json_path, "detail": str(exc)},
            ) from exc
        except OSError as exc:
            raise InputError(
                "failed to read --sli-json-path",
                error_type="SLI_JSON_PATH_READ_ERROR",
                details={"path": sli_json_path, "detail": str(exc)},
            ) from exc
        try:
            payload = json.loads(content)
        except json.JSONDecodeError as exc:
            raise InputError(
                "invalid JSON in --sli-json-path",
                error_type="SLI_JSON_PATH_INVALID_JSON",
                details={"path": sli_json_path, "detail": str(exc)},
            ) from exc

    if not isinstance(payload, dict):
        raise InputError(
            "SLI JSON must be an object",
            error_type="SLI_JSON_INVALID_TYPE",
            details={"actual_type": type(payload).__name__},
        )
    return payload


def decide_rollout(
    metrics: dict[str, Any],
    *,
    min_success_rate: float,
    max_shadow_mismatch_rate: float,
    max_chain_breaks: int,
) -> tuple[str, list[str]]:
    success_rate = float(
        metrics.get("success_rate", metrics.get("workflow_success_rate", 0.0))
    )
    shadow_mismatch_rate = float(metrics.get("shadow_mismatch_rate", 0.0))
    chain_breaks = int(metrics.get("chain_breaks", 0))

    rollback_reasons: list[str] = []
    hold_reasons: list[str] = []

    if success_rate < min_success_rate:
        rollback_reasons.append(
            f"success_rate={success_rate} < min_success_rate={min_success_rate}"
        )
    if chain_breaks > max_chain_breaks:
        rollback_reasons.append(
            f"chain_breaks={chain_breaks} > max_chain_breaks={max_chain_breaks}"
        )
    if shadow_mismatch_rate > max_shadow_mismatch_rate:
        hold_reasons.append(
            "shadow_mismatch_rate="
            f"{shadow_mismatch_rate} > max_shadow_mismatch_rate={max_shadow_mismatch_rate}"
        )

    if rollback_reasons:
        return ROLLBACK, rollback_reasons + hold_reasons
    if hold_reasons:
        return CANARY_HOLD, hold_reasons
    return (
        GO,
        [
            "all checks passed: "
            f"success_rate={success_rate}, "
            f"shadow_mismatch_rate={shadow_mismatch_rate}, "
            f"chain_breaks={chain_breaks}"
        ],
    )


def build_output(
    decision: str,
    reasons: list[str],
    metrics: dict[str, Any],
    *,
    min_success_rate: float,
    max_shadow_mismatch_rate: float,
    max_chain_breaks: int,
) -> dict[str, Any]:
    return {
        "decision": decision,
        "reason": "; ".join(reasons),
        "reasons": reasons,
        "metrics": metrics,
        "thresholds": {
            "min_success_rate": min_success_rate,
            "max_shadow_mismatch_rate": max_shadow_mismatch_rate,
            "max_chain_breaks": max_chain_breaks,
        },
    }


def _build_input_error_payload(exc: Exception) -> dict[str, Any]:
    if isinstance(exc, InputError):
        payload: dict[str, Any] = {
            "error": "INPUT_ERROR",
            "error_type": exc.error_type,
            "message": str(exc),
        }
        if exc.details:
            payload["details"] = exc.details
        return payload
    return {
        "error": "INPUT_ERROR",
        "error_type": "INVALID_INPUT",
        "message": str(exc),
    }


def emit_input_error(*, exc: Exception, output_format: str, pretty: bool) -> None:
    payload = _build_input_error_payload(exc)
    if output_format == "json":
        indent = 2 if pretty else None
        print(json.dumps(payload, ensure_ascii=True, sort_keys=True, indent=indent))
        return
    if "details" in payload:
        print(f"INPUT_ERROR: {payload['error_type']}: {payload['message']}")
    else:
        print(f"INPUT_ERROR: {payload['message']}")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        metrics = load_sli_metrics(sli_json=args.sli_json, sli_json_path=args.sli_json_path)
        decision, reasons = decide_rollout(
            metrics,
            min_success_rate=args.min_success_rate,
            max_shadow_mismatch_rate=args.max_shadow_mismatch_rate,
            max_chain_breaks=args.max_chain_breaks,
        )
    except (InputError, ValueError, TypeError) as exc:
        emit_input_error(exc=exc, output_format=args.output_format, pretty=args.pretty)
        return 3

    output = build_output(
        decision,
        reasons,
        metrics,
        min_success_rate=args.min_success_rate,
        max_shadow_mismatch_rate=args.max_shadow_mismatch_rate,
        max_chain_breaks=args.max_chain_breaks,
    )

    if args.output_format == "json":
        indent = 2 if args.pretty else None
        print(json.dumps(output, ensure_ascii=True, sort_keys=True, indent=indent))
    else:
        print(output["decision"])
        print(output["reason"])

    return _EXIT_CODES[decision]


if __name__ == "__main__":
    sys.exit(main())
