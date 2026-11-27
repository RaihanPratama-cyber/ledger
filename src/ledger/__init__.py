"""Ledger — an accountable support-triage agent.

Every decision the agent makes is typed, scored, and written to a
hash-chained audit log. Irreversible actions always need a human.
A kill switch freezes all actions. Humans can override any decision,
and the override itself is logged — including when the agent was wrong.

Standard library only. The classifier is rule-based by default and works
fully offline; an optional LLM hook (OpenAI-compatible endpoint) can be
enabled with LEDGER_LLM_URL / LEDGER_LLM_KEY. When the LLM is absent or
fails, the agent falls back to rules and says so in the log.
"""

from .agent import LedgerAgent, AgentResult
from .audit import AuditLog
from .classifier import Classification
from .policy import Policy

__all__ = ["LedgerAgent", "AgentResult", "AuditLog", "Classification", "Policy"]
__version__ = "1.0.0"
