"""Append-only tamper-evident file ledger."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from local_workflow_core.domain.models import AuditEvent


def hash_event(event: AuditEvent) -> str:
    metadata_str = json.dumps(event.metadata, sort_keys=True, separators=(",", ":"))
    material = "|".join(
        [
            event.event_id,
            event.run_id,
            event.event_type,
            event.actor,
            event.payload_hash,
            event.timestamp,
            event.prev_hash,
            metadata_str,
        ]
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


class FileAuditLedger:
    """JSONL append-only ledger with hash chaining."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.touch()

    def last_hash(self) -> str:
        last_line = ""
        with self.path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    last_line = line
        if not last_line:
            return ""
        return json.loads(last_line)["event_hash"]

    def append(self, event: AuditEvent) -> str:
        event_hash = hash_event(event)
        entry = {
            "event": {
                "event_id": event.event_id,
                "run_id": event.run_id,
                "event_type": event.event_type,
                "actor": event.actor,
                "payload_hash": event.payload_hash,
                "timestamp": event.timestamp,
                "prev_hash": event.prev_hash,
                "metadata": event.metadata,
            },
            "event_hash": event_hash,
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=True) + "\n")
        return event_hash
