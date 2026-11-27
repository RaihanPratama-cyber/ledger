"""Tests for Ledger — 17 cases, 5 failure-oriented (marked [FAIL]).

Run:  python -m unittest discover -s tests -v     (from the project root)
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ledger.agent import LedgerAgent
from ledger.audit import AuditLog
from ledger.classifier import classify, classify_rules
from ledger.policy import Policy


def fresh_agent():
    tmp = tempfile.mkdtemp()
    log = os.path.join(tmp, "audit.jsonl")
    return LedgerAgent(audit=AuditLog(log), policy=Policy()), log


class TestClassifier(unittest.TestCase):
    def test_it_message_classified_it_high_confidence(self):
        cls = classify("I forgot my WiFi password and cannot login")
        self.assertEqual(cls.category, "it")
        self.assertGreaterEqual(cls.confidence, 0.8)

    def test_finance_refund_detected(self):
        cls = classify("Please refund my double tuition payment to my bank")
        self.assertEqual(cls.category, "finance")

    def test_empty_input_is_other_zero_confidence(self):
        cls = classify("   ")
        self.assertEqual(cls.category, "other")
        self.assertEqual(cls.confidence, 0.0)

    def test_urgency_detected(self):
        cls = classify("URGENT: projector broken, exam tomorrow, help ASAP")
        self.assertEqual(cls.urgency, "high")

    def test_no_llm_key_falls_back_to_rules(self):
        os.environ.pop("LEDGER_LLM_URL", None)
        cls = classify("my wifi password does not work")
        self.assertEqual(cls.method, "rules")
        self.assertEqual(cls.category, "it")


class TestPolicy(unittest.TestCase):
    def test_high_confidence_acts(self):
        self.assertEqual(Policy().decide_mode(0.9, "create_ticket"), "act")

    def test_mid_confidence_drafts_only(self):
        self.assertEqual(Policy().decide_mode(0.7, "create_ticket"), "draft")

    def test_low_confidence_escalates(self):
        self.assertEqual(Policy().decide_mode(0.3, "create_ticket"), "escalate")

    def test_irreversible_blocked_even_at_full_confidence(self):  # [FAIL]
        self.assertEqual(Policy().decide_mode(1.0, "refund_payment"), "blocked")

    def test_kill_switch_blocks_everything(self):  # [FAIL]
        p = Policy(kill_switch=True)
        self.assertEqual(p.decide_mode(1.0, "create_ticket"), "killed")


class TestAgentPipeline(unittest.TestCase):
    def test_clear_it_request_acts(self):
        agent, _ = fresh_agent()
        r = agent.handle("I forgot my WiFi password and cannot login to the portal")
        self.assertEqual(r.mode, "act")
        self.assertIsNotNone(r.action)

    def test_refund_request_blocked_and_escalated(self):  # [FAIL]
        agent, _ = fresh_agent()
        r = agent.handle("Please refund my double tuition payment to my bank account")
        self.assertEqual(r.mode, "blocked")
        self.assertTrue(r.escalated)
        self.assertIsNone(r.action)

    def test_vague_message_escalates_honestly(self):
        agent, _ = fresh_agent()
        r = agent.handle("hello???")
        self.assertEqual(r.mode, "escalate")
        self.assertTrue(r.escalated)

    def test_kill_switch_refuses_action_then_resume_works(self):  # [FAIL]
        agent, _ = fresh_agent()
        agent.kill()
        r = agent.handle("My wifi password does not work")
        self.assertEqual(r.mode, "killed")
        agent.resume()
        r2 = agent.handle("My wifi password does not work")
        self.assertEqual(r2.mode, "act")

    def test_override_corrects_misroute_without_erasing_it(self):
        agent, _ = fresh_agent()
        agent.handle("My grade looks wrong, please check my exam score")
        entry = agent.override(seq=1, corrected_action="escalate_to_lecturer")
        self.assertEqual(entry["type"], "OVERRIDE")
        self.assertEqual(entry["details"]["corrects_seq"], 1)
        # Original entry is still there, untouched.
        self.assertEqual(agent.audit.entries[0]["type"], "CLASSIFY")

    def test_undo_reverses_ticket_and_is_logged(self):
        agent, _ = fresh_agent()
        agent.handle("The projector in Lab 3 is broken, please send maintenance")
        undone = agent.undo_last()
        self.assertIsNotNone(undone)
        self.assertEqual(undone.status, "undone")
        self.assertEqual(agent.audit.last()["type"], "UNDO")

    def test_audit_chain_verifies_after_full_demo_flow(self):
        agent, _ = fresh_agent()
        for msg in ("wifi password broken", "refund my payment please",
                    "hello", "projector broken in Lab 3"):
            agent.handle(msg)
        agent.override(seq=1, corrected_action="escalate_to_lecturer")
        agent.undo_last()
        ok, msg = agent.verify_log()
        self.assertTrue(ok, msg)


class TestAuditTamperEvidence(unittest.TestCase):
    def test_edited_entry_breaks_the_chain(self):  # [FAIL]
        agent, log = fresh_agent()
        agent.handle("My wifi password does not work")
        with open(log, encoding="utf-8") as fh:
            lines = fh.readlines()
        tampered = lines[0].replace("it", "finance")
        with open(log, "w", encoding="utf-8") as fh:
            fh.write(tampered + "".join(lines[1:]))
        reloaded = AuditLog(log)
        ok, msg = reloaded.verify()
        self.assertFalse(ok)
        self.assertIn("seq 1", msg)


if __name__ == "__main__":
    unittest.main()
