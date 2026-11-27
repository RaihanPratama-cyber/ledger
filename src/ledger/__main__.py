"""Ledger CLI.

Usage:
  python -m ledger demo            # run the scripted demo (6 messages)
  python -m ledger run "message"   # handle one message
  python -m ledger verify          # verify the audit chain
  python -m ledger report          # build the HTML audit report
  python -m ledger kill | resume   # human kill switch
  python -m ledger undo            # undo last reversible action
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from ledger.agent import LedgerAgent  # noqa: E402
from ledger.audit import AuditLog  # noqa: E402
from ledger.policy import Policy  # noqa: E402
from ledger.report import build_report  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.environ.get("LEDGER_DATA", os.path.join(ROOT, "data"))
LOG_PATH = os.path.join(DATA_DIR, "audit.jsonl")
REPORT_PATH = os.path.join(DATA_DIR, "audit-report.html")


def _agent() -> LedgerAgent:
    os.makedirs(DATA_DIR, exist_ok=True)
    return LedgerAgent(audit=AuditLog(LOG_PATH), policy=Policy())


def _show(result) -> None:
    cls = result.classification
    print(f"  category   : {cls.category} (confidence {cls.confidence:.2f}, "
          f"urgency {cls.urgency}, method {cls.method})")
    print(f"  evidence   : {', '.join(cls.evidence[:3])}")
    print(f"  mode       : {result.mode.upper()} — {result.reason}")
    if result.action:
        print(f"  action     : {result.action.name} [{result.action.status}]")
    if result.escalated:
        print("  action     : NONE — handed to a human")


def cmd_run(message: str) -> int:
    agent = _agent()
    print(f"IN: {message!r}")
    _show(agent.handle(message))
    ok, msg = agent.verify_log()
    print(f"  audit      : {msg}")
    return 0


def cmd_verify() -> int:
    agent = _agent()
    ok, msg = agent.verify_log()
    print(("OK  " if ok else "FAIL") + f" {msg}")
    return 0 if ok else 1


def cmd_report() -> int:
    n = build_report(LOG_PATH, REPORT_PATH)
    print(f"report: {n} entries -> {REPORT_PATH}")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd, args = argv[1], argv[2:]
    if cmd == "run" and args:
        return cmd_run(" ".join(args))
    if cmd == "verify":
        return cmd_verify()
    if cmd == "report":
        return cmd_report()
    if cmd == "kill":
        _agent().kill()
        print("KILL SWITCH ON — all actions frozen")
        return 0
    if cmd == "resume":
        _agent().resume()
        print("kill switch lifted")
        return 0
    if cmd == "undo":
        action = _agent().undo_last()
        print(f"undone: {action.name}" if action else "nothing to undo")
        return 0
    if cmd == "demo":
        root = os.path.dirname(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))))
        sys.path.insert(0, root)
        from demo import demo as demo_mod
        return demo_mod.run()
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
