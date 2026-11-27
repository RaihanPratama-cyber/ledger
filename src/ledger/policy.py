"""Policy: the accountability rules the agent cannot override by itself.

- Confidence thresholds decide auto-act vs draft-only vs escalate.
- Irreversible actions ALWAYS need a human, no matter the confidence.
- The kill switch freezes every action until a human lifts it.
"""

from __future__ import annotations

from dataclasses import dataclass

# Actions that cannot be undone. The agent may propose them, never do them.
IRREVERSIBLE_ACTIONS = frozenset({
    "refund_payment",
    "delete_account",
    "change_grade",
    "send_payment",
    "publish_public",
})


@dataclass
class Policy:
    auto_act_threshold: float = 0.80   # >= this: agent may act alone
    draft_threshold: float = 0.60      # >= this: draft for human review
    # Below draft_threshold: escalate to a human, no action taken.
    kill_switch: bool = False          # when True, ALL actions are refused

    def decide_mode(self, confidence: float, action: str) -> str:
        """Return 'act' | 'draft' | 'escalate' | 'blocked' | 'killed'."""
        if self.kill_switch:
            return "killed"
        if action in IRREVERSIBLE_ACTIONS:
            return "blocked"
        if confidence >= self.auto_act_threshold:
            return "act"
        if confidence >= self.draft_threshold:
            return "draft"
        return "escalate"

    def explain(self, confidence: float, action: str) -> str:
        mode = self.decide_mode(confidence, action)
        reasons = {
            "killed": "kill switch is ON — a human froze all actions",
            "blocked": f"'{action}' is irreversible — human approval required",
            "act": f"confidence {confidence:.2f} >= auto-act {self.auto_act_threshold}",
            "draft": f"confidence {confidence:.2f} in draft band "
                     f"[{self.draft_threshold}, {self.auto_act_threshold})",
            "escalate": f"confidence {confidence:.2f} < draft {self.draft_threshold}",
        }
        return reasons[mode]
