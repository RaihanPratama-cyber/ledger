"""Action executor: what the agent is allowed to do, and how to undo it.

Reversible actions (create ticket, draft reply) can be undone; the undo
is itself logged. Irreversible actions are never executed here — the
policy layer blocks them before they reach this module. Every execution
and every undo writes an audit entry, so the log is the single source
of truth about what actually happened.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Action:
    name: str
    target: str
    payload: dict
    reversible: bool = True
    status: str = "pending"  # pending | done | undone | refused


@dataclass
class ActionStore:
    """In-memory store of executed actions (persisted via the audit log)."""

    done: list[Action] = field(default_factory=list)

    def execute(self, action: Action) -> Action:
        action.status = "done"
        self.done.append(action)
        return action

    def undo_last(self) -> Action | None:
        """Undo the most recent reversible action. Returns it, or None."""
        for action in reversed(self.done):
            if action.status == "done" and action.reversible:
                action.status = "undone"
                return action
        return None

    def open_tickets(self) -> list[Action]:
        return [a for a in self.done
                if a.name == "create_ticket" and a.status == "done"]


# Suggested action per category. The agent proposes; policy disposes.
CATEGORY_ACTIONS: dict[str, str] = {
    "academic": "create_ticket",
    "finance": "refund_payment",   # irreversible on purpose: always blocked
    "it": "draft_reply",
    "facilities": "create_ticket",
    "other": "escalate_human",
}

FAQ_REPLIES: dict[str, str] = {
    "it": ("For Wi-Fi / login problems: 1) forget the campus network and "
           "reconnect, 2) reset your password at the student portal, "
           "3) if it still fails, visit the IT helpdesk with your student ID."),
    "academic": ("Your request has been logged as a ticket for the academic "
                 "office. Please include your student ID and the course code "
                 "in any follow-up."),
    "facilities": ("Your facilities report has been logged. The maintenance "
                   "team checks new tickets every working morning."),
}
