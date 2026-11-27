"""Hash-chained audit log: every decision is append-only and verifiable.

Each entry stores the SHA-256 of the previous entry, so deleting or
editing any line breaks the chain. `verify()` recomputes the whole
chain and reports exactly where it breaks. This is the "shows the work"
layer: nothing the agent does is invisible.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone


def _entry_hash(entry: dict) -> str:
    canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


class AuditLog:
    def __init__(self, path: str):
        self.path = path
        self.entries: list[dict] = []
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        self.entries.append(json.loads(line))

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def append(self, decision_type: str, details: dict) -> dict:
        prev_hash = self.entries[-1]["hash"] if self.entries else "GENESIS"
        entry = {
            "seq": len(self.entries) + 1,
            "ts": self._now(),
            "type": decision_type,
            "details": details,
            "prev_hash": prev_hash,
        }
        entry["hash"] = _entry_hash(entry)
        self.entries.append(entry)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def verify(self) -> tuple[bool, str]:
        """Recompute the chain. Returns (ok, message)."""
        prev = "GENESIS"
        for entry in self.entries:
            if entry["prev_hash"] != prev:
                return False, f"chain broken at seq {entry['seq']}: prev_hash mismatch"
            check = dict(entry)
            stored = check.pop("hash")
            if _entry_hash(check) != stored:
                return False, f"entry seq {entry['seq']} was modified after logging"
            prev = stored
        return True, f"chain intact: {len(self.entries)} entries verified"

    def by_type(self, decision_type: str) -> list[dict]:
        return [e for e in self.entries if e["type"] == decision_type]

    def last(self) -> dict | None:
        return self.entries[-1] if self.entries else None
