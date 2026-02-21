"""Offline unit tests for rollout guard decision boundaries."""

from __future__ import annotations

import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from contextlib import redirect_stdout

from scripts.rollout_guard_offline import CANARY_HOLD
from scripts.rollout_guard_offline import GO
from scripts.rollout_guard_offline import ROLLBACK
from scripts.rollout_guard_offline import decide_rollout
from scripts.rollout_guard_offline import main


class TestRolloutGuardOffline(unittest.TestCase):
    def test_go_on_exact_threshold_boundaries(self) -> None:
        decision, reasons = decide_rollout(
            {
                "success_rate": 0.95,
                "shadow_mismatch_rate": 0.20,
                "chain_breaks": 0,
            },
            min_success_rate=0.95,
            max_shadow_mismatch_rate=0.20,
            max_chain_breaks=0,
        )
        self.assertEqual(decision, GO)
        self.assertTrue(any("all checks passed" in reason for reason in reasons))

    def test_canary_hold_when_shadow_mismatch_exceeds_boundary(self) -> None:
        decision, reasons = decide_rollout(
            {
                "success_rate": 0.95,
                "shadow_mismatch_rate": 0.200001,
                "chain_breaks": 0,
            },
            min_success_rate=0.95,
            max_shadow_mismatch_rate=0.20,
            max_chain_breaks=0,
        )
        self.assertEqual(decision, CANARY_HOLD)
        self.assertTrue(any("shadow_mismatch_rate" in reason for reason in reasons))

    def test_rollback_when_success_rate_below_boundary(self) -> None:
        decision, reasons = decide_rollout(
            {
                "success_rate": 0.949999,
                "shadow_mismatch_rate": 0.0,
                "chain_breaks": 0,
            },
            min_success_rate=0.95,
            max_shadow_mismatch_rate=0.20,
            max_chain_breaks=0,
        )
        self.assertEqual(decision, ROLLBACK)
        self.assertTrue(any("success_rate" in reason for reason in reasons))

    def test_rollback_when_chain_breaks_exceed_boundary(self) -> None:
        decision, reasons = decide_rollout(
            {
                "success_rate": 1.0,
                "shadow_mismatch_rate": 0.0,
                "chain_breaks": 1,
            },
            min_success_rate=0.95,
            max_shadow_mismatch_rate=0.20,
            max_chain_breaks=0,
        )
        self.assertEqual(decision, ROLLBACK)
        self.assertTrue(any("chain_breaks" in reason for reason in reasons))

    def test_text_output_contains_decision_and_reason(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main(
                [
                    "--sli-json",
                    json.dumps(
                        {
                            "success_rate": 0.90,
                            "shadow_mismatch_rate": 0.25,
                            "chain_breaks": 0,
                        }
                    ),
                    "--min-success-rate",
                    "0.95",
                    "--max-shadow-mismatch-rate",
                    "0.20",
                    "--max-chain-breaks",
                    "0",
                ]
            )
        lines = [line for line in stdout.getvalue().strip().splitlines() if line]
        self.assertEqual(code, 2)
        self.assertEqual(lines[0], ROLLBACK)
        self.assertIn("success_rate", lines[1])

    def test_json_output_is_machine_readable(self) -> None:
        with TemporaryDirectory() as td:
            sli_path = Path(td) / "sli.json"
            sli_path.write_text(
                json.dumps(
                    {
                        "workflow_success_rate": 0.99,
                        "shadow_mismatch_rate": 0.01,
                        "chain_breaks": 0,
                    }
                ),
                encoding="utf-8",
            )

            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = main([
                    "--sli-json-path",
                    str(sli_path),
                    "--min-success-rate",
                    "0.95",
                    "--max-shadow-mismatch-rate",
                    "0.20",
                    "--max-chain-breaks",
                    "0",
                    "--output-format",
                    "json",
                ])

            payload = json.loads(stdout.getvalue())
            self.assertEqual(code, 0)
            self.assertEqual(payload["decision"], GO)
            self.assertIn("reason", payload)
            self.assertEqual(payload["thresholds"]["max_chain_breaks"], 0)

    def test_missing_sli_json_path_returns_input_error_exit_code(self) -> None:
        with TemporaryDirectory() as td:
            missing_path = Path(td) / "missing-sli.json"
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = main(
                    [
                        "--sli-json-path",
                        str(missing_path),
                        "--output-format",
                        "json",
                    ]
                )

        payload = json.loads(stdout.getvalue())
        self.assertEqual(code, 3)
        self.assertEqual(payload["error"], "INPUT_ERROR")
        self.assertEqual(payload["error_type"], "SLI_JSON_PATH_NOT_FOUND")
        self.assertEqual(payload["details"]["path"], str(missing_path))
        self.assertIn("failed to read --sli-json-path", payload["message"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
