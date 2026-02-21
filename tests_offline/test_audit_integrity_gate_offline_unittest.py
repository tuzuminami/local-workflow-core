"""Offline unit tests for audit integrity gate decisions."""

from __future__ import annotations

import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from contextlib import redirect_stdout

from scripts.audit_integrity_gate_offline import main


class TestAuditIntegrityGateOffline(unittest.TestCase):
    def test_pass_when_integrity_is_valid(self) -> None:
        with TemporaryDirectory() as td:
            ledger_path = Path(td) / "audit.jsonl"
            self._write_entries(ledger_path, self._entries_with_chain_breaks(0))

            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = main(
                    [
                        "--audit-path",
                        str(ledger_path),
                        "--max-chain-breaks",
                        "0",
                        "--min-event-count",
                        "2",
                    ]
                )

            lines = [line for line in stdout.getvalue().strip().splitlines() if line]
            self.assertEqual(code, 0)
            self.assertEqual(lines[0], "AUDIT_INTEGRITY_GATE_PASSED")

    def test_fail_when_chain_breaks_exceed_limit(self) -> None:
        with TemporaryDirectory() as td:
            ledger_path = Path(td) / "audit.jsonl"
            self._write_entries(ledger_path, self._entries_with_chain_breaks(1))

            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = main(
                    [
                        "--audit-path",
                        str(ledger_path),
                        "--max-chain-breaks",
                        "0",
                        "--min-event-count",
                        "1",
                    ]
                )

            output = stdout.getvalue()
            self.assertEqual(code, 1)
            self.assertIn("AUDIT_INTEGRITY_GATE_FAILED", output)
            self.assertIn("chain_breaks=1 > max_chain_breaks=0", output)

    def test_fail_when_event_count_is_below_minimum(self) -> None:
        with TemporaryDirectory() as td:
            ledger_path = Path(td) / "audit.jsonl"
            ledger_path.write_text("", encoding="utf-8")

            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = main(
                    [
                        "--audit-path",
                        str(ledger_path),
                        "--min-event-count",
                        "1",
                    ]
                )

            output = stdout.getvalue()
            self.assertEqual(code, 1)
            self.assertIn("AUDIT_INTEGRITY_GATE_FAILED", output)
            self.assertIn("audit_event_count=0 < min_event_count=1", output)

    def test_fail_with_multiple_reasons(self) -> None:
        with TemporaryDirectory() as td:
            ledger_path = Path(td) / "audit.jsonl"
            self._write_entries(ledger_path, self._entries_with_chain_breaks(1))

            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = main(
                    [
                        "--audit-path",
                        str(ledger_path),
                        "--max-chain-breaks",
                        "0",
                        "--min-event-count",
                        "3",
                    ]
                )

            output = stdout.getvalue()
            self.assertEqual(code, 1)
            self.assertIn("AUDIT_INTEGRITY_GATE_FAILED", output)
            self.assertIn("chain_breaks=1 > max_chain_breaks=0", output)
            self.assertIn("audit_event_count=2 < min_event_count=3", output)

    def test_pass_on_exact_threshold_boundaries(self) -> None:
        with TemporaryDirectory() as td:
            ledger_path = Path(td) / "audit.jsonl"
            self._write_entries(ledger_path, self._entries_with_chain_breaks(1))

            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = main(
                    [
                        "--audit-path",
                        str(ledger_path),
                        "--max-chain-breaks",
                        "1",
                        "--min-event-count",
                        "2",
                    ]
                )

            lines = [line for line in stdout.getvalue().strip().splitlines() if line]
            self.assertEqual(code, 0)
            self.assertEqual(lines[0], "AUDIT_INTEGRITY_GATE_PASSED")

    def _write_entries(self, path: Path, entries: list[dict[str, object]]) -> None:
        content = "".join(f"{json.dumps(entry, ensure_ascii=True)}\n" for entry in entries)
        path.write_text(content, encoding="utf-8")

    def _entries_with_chain_breaks(self, chain_breaks: int) -> list[dict[str, object]]:
        second_prev_hash = "hash-1"
        if chain_breaks > 0:
            second_prev_hash = "wrong-prev"
        return [
            {
                "event": {
                    "run_id": "run-1",
                    "event_type": "workflow.started",
                    "prev_hash": "",
                },
                "event_hash": "hash-1",
            },
            {
                "event": {
                    "run_id": "run-1",
                    "event_type": "workflow.completed",
                    "prev_hash": second_prev_hash,
                },
                "event_hash": "hash-2",
            },
        ]


if __name__ == "__main__":
    unittest.main(verbosity=2)
