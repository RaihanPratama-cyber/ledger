"""LedgerAgent — the orchestrator.

Pipeline for every incoming message (each step is a typed, logged
decision — see DECISION-MAP.md):

  1. CLASSIFY   — category + confidence + urgency (rules, optional LLM)
  2. ROUTE      — policy decides: act / draft / escalate / blocked / killed
  3. ACT        — execute the reversible action, or refuse with a reason
  4. (human) OVERRIDE — a human corrects a decision; logged, never silent
  5. (human) UNDO     — reverse the last reversible action; logged

The agent never hides uncertainty: low confidence escalates, failures
are logged as failures, and the audit log is verifiable by anyone.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from .actions import (
    CATEGORY_ACTIONS,
    FAQ_REPLIES,
    Action,
    ActionStore,
)
from .audit import AuditLog
from .classifier import Classification, classify
from .policy import Policy


@dataclass
class AgentResult:
    message: str
    classification: Classification
    mode: str            # act | draft | escalate | blocked | killed
    reason: str
    action: Action | None = None
    escalated: bool = False


@dataclass
class LedgerAgent:
    audit: AuditLog
    policy: Policy = field(default_factory=Policy)
    store: ActionStore = field(default_factory=ActionStore)

    # -- main pipeline -------------------------------------------------
    def handle(self, message: str) -> AgentResult:
        text = (message or "").strip()
        msg_hash = hashlib.sha256(text.encode()).hexdigest()[:12]

        # Decision 1: CLASSIFY
        cls = classify(text)
        self.audit.append("CLASSIFY", {
            "input_hash": msg_hash, **cls.to_dict(),
        })

        # Decision 2: ROUTE (policy)
        action_name = CATEGORY_ACTIONS.get(cls.category, "escalate_human")
        mode = self.policy.decide_mode(cls.confidence, action_name)
        reason = self.policy.explain(cls.confidence, action_name)
        self.audit.append("ROUTE", {
            "input_hash": msg_hash, "proposed_action": action_name,
            "mode": mode, "reason": reason,
        })

        # Decision 3: ACT (or refuse, honestly)
        if mode == "act":
            action = self._do(action_name, text, cls)
            self.audit.append("ACT", {
                "input_hash": msg_hash, "action": action.name,
                "status": action.status,
                "detail": f"executed {action.name} for {action.target}",
            })
            return AgentResult(text, cls, mode, reason, action=action)
        if mode == "draft":
            action = Action(name="draft_reply", target="student",
                            payload={"text": FAQ_REPLIES.get(cls.category, ""),
                                     "needs_review": True})
            self.store.execute(action)
            self.audit.append("ACT", {
                "input_hash": msg_hash, "action": "draft_reply",
                "status": "done",
                "detail": "draft saved for human review, NOT sent",
            })
            return AgentResult(text, cls, mode, reason, action=action)
        # escalate / blocked / killed: no action, say why
        self.audit.append("ACT", {
            "input_hash": msg_hash, "action": action_name,
            "status": "refused",
            "detail": f"no action taken: {reason}",
        })
        return AgentResult(text, cls, mode, reason, escalated=True)

    def _do(self, action_name: str, text: str, cls: Classification) -> Action:
        if action_name == "create_ticket":
            action = Action(name="create_ticket", target="helpdesk",
                            payload={"category": cls.category,
                                     "urgency": cls.urgency,
                                     "summary": text[:120]})
        elif action_name == "draft_reply":
            action = Action(name="draft_reply", target="student",
                            payload={"text": FAQ_REPLIES.get(cls.category, "")})
        else:  # escalate_human and anything unexpected
            action = Action(name="escalate_human", target="human_on_call",
                            payload={"reason": "no safe automated action"})
        return self.store.execute(action)

    # -- human controls ------------------------------------------------
    def kill(self, by: str = "human") -> dict:
        """Freeze all actions. Logged. Only a human calls this."""
        self.policy.kill_switch = True
        return self.audit.append("KILL_SWITCH", {
            "state": "ON", "by": by,
            "note": "all actions refused until lifted",
        })

    def resume(self, by: str = "human") -> dict:
        self.policy.kill_switch = False
        return self.audit.append("KILL_SWITCH", {"state": "OFF", "by": by})

    def override(self, seq: int, corrected_action: str, by: str = "human") -> dict:
        """Correct a past decision. The original entry stays untouched;
        the correction is a new, linked entry — the agent's mistake is
        part of the record, not erased from it."""
        target = next((e for e in self.audit.entries if e["seq"] == seq), None)
        if target is None:
            raise ValueError(f"no audit entry with seq {seq}")
        return self.audit.append("OVERRIDE", {
            "corrects_seq": seq,
            "original_type": target["type"],
            "original_details": target["details"],
            "corrected_action": corrected_action,
            "by": by,
            "note": "human correction recorded; original entry preserved",
        })

    def undo_last(self, by: str = "human") -> Action | None:
        action = self.store.undo_last()
        self.audit.append("UNDO", {
            "undone_action": action.name if action else None,
            "by": by,
            "detail": ("reversed last reversible action"
                       if action else "nothing reversible to undo"),
        })
        return action

    def verify_log(self) -> tuple[bool, str]:
        return self.audit.verify()
