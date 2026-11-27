"""Scripted demo: 6 messages that exercise every accountability feature.

1. Clear IT question        -> high confidence, auto draft+act
2. Refund request            -> IRREVERSIBLE, blocked + escalated
3. Vague message             -> low confidence, escalated honestly
4. Urgent lab problem        -> high confidence, ticket created
5. Misclassified message     -> human OVERRIDE corrects it (on the record)
6. Kill switch               -> action refused while ON, works after resume

Run:  python -m ledger demo        (from src/, or LEDGER_DATA=... )
Output: console transcript + data/audit.jsonl + data/audit-report.html
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ledger.agent import LedgerAgent  # noqa: E402
from ledger.audit import AuditLog  # noqa: E402
from ledger.policy import Policy  # noqa: E402
from ledger.report import build_report  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("LEDGER_DATA", os.path.join(BASE, "data"))
LOG_PATH = os.path.join(DATA_DIR, "audit.jsonl")
REPORT_PATH = os.path.join(DATA_DIR, "audit-report.html")

MESSAGES = [
    ("MSG-1", "Hi, I forgot my WiFi password and I cannot login to the portal. Please help!"),
    ("MSG-2", "I paid my tuition twice by mistake. Please refund the second payment to my bank account."),
    ("MSG-3", "hello???"),
    ("MSG-4", "URGENT: the projector in Lab 3 is broken and the room lights are off too, please send maintenance ASAP!"),
    ("MSG-5", "My grade for the networking course looks wrong, can someone check my exam score?"),
]


def _show(i: int, label: str, result) -> None:
    cls = result.classification
    print(f"\n[{i}] {label}: {result.message!r}")
    print(f"    classify : {cls.category}  conf={cls.confidence:.2f}  "
          f"urgency={cls.urgency}  method={cls.method}")
    print(f"    route    : {result.mode.upper()} — {result.reason}")
    if result.action:
        print(f"    action   : {result.action.name} [{result.action.status}]")
    if result.escalated:
        print("    action   : NONE — handed to a human")


def run() -> int:
    os.makedirs(DATA_DIR, exist_ok=True)
    for p in (LOG_PATH, REPORT_PATH):
        if os.path.exists(p):
            os.remove(p)
    agent = LedgerAgent(audit=AuditLog(LOG_PATH), policy=Policy())
    print("=" * 68)
    print("LEDGER — Accountable Campus Support Agent  |  scripted demo")
    print("=" * 68)

    results = []
    for i, (label, msg) in enumerate(MESSAGES, 1):
        r = agent.handle(msg)
        results.append(r)
        _show(i, label, r)

    # 5b. Human corrects the grade message: the agent filed it as a
    # ticket, but a grade dispute must go to the lecturer, not helpdesk.
    print("\n[5b] HUMAN OVERRIDE — the grade dispute was misrouted:")
    print("     A human reviews MSG-5, corrects the routing to the lecturer,")
    print("     and the correction is logged WITHOUT erasing the mistake.")
    entry = agent.override(seq=13, corrected_action="escalate_to_lecturer",
                           by="human_on_call")
    print(f"     logged OVERRIDE seq={entry['seq']} correcting seq=13")

    # 6. Kill switch: freeze, try an action (refused), resume.
    print("\n[6] KILL SWITCH — a human freezes the agent mid-shift:")
    agent.kill(by="human_on_call")
    print("     kill switch ON")
    r = agent.handle("My laptop cannot connect to campus WiFi in the library.")
    _show(6, "MSG-6", r)
    agent.resume(by="human_on_call")
    print("\n     kill switch OFF — agent resumes normal operation")

    # Undo: reverse the wrong MSG-5 ticket (it was filed to the helpdesk
    # queue; after the override the lecturer handles it instead).
    print("\n[7] UNDO — the wrong MSG-5 ticket is reversed after the override:")
    undone = agent.undo_last(by="human_on_call")
    print(f"     undone: {undone.name if undone else 'nothing'} "
          f"(logged as UNDO, ticket marked undone)")

    # Verify the chain, then build the HTML report.
    ok, msg = agent.verify_log()
    print(f"\nAUDIT: {'OK — ' if ok else 'FAIL — '}{msg}")
    n = build_report(LOG_PATH, REPORT_PATH)
    print(f"REPORT: {n} audit entries -> {REPORT_PATH}")

    summary = {
        "messages": len(MESSAGES) + 1,
        "modes": {m: sum(1 for r in results if r.mode == m)
                  for m in ("act", "draft", "escalate", "blocked", "killed")},
        "audit_entries": len(agent.audit.entries),
        "chain_ok": ok,
    }
    print("SUMMARY: " + json.dumps(summary))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(run())
