from pathlib import Path

from local_workflow_core.audit.ledger import FileAuditLedger
from local_workflow_core.domain.models import AuditEvent


def test_append_event(tmp_path: Path) -> None:
    ledger_path = tmp_path / "audit.jsonl"
    ledger = FileAuditLedger(ledger_path)
    event = AuditEvent(
        event_id="e1",
        run_id="r1",
        event_type="workflow.started",
        actor="test",
        payload_hash="abc",
        prev_hash="",
    )
    event_hash = ledger.append(event)
    assert len(event_hash) == 64
    assert ledger.last_hash() == event_hash

