# Accountability Layer — Ledger

## Data sources and system state

- **Input:** one student message at a time (CLI arg or scripted demo).
  Only a SHA-256 hash of the message is stored in the audit log — no
  raw personal data in the trail.
- **State:** in-memory action store (tickets, drafts) + append-only
  audit log `data/audit.jsonl` + generated HTML report
  `data/audit-report.html`. The log is the source of truth; the store
  can be rebuilt from it.
- **No external data:** no personal or confidential data is used.
  The demo messages are invented examples, not real student data.

## Permissions and access controls

- The agent's action surface is a closed allow-list
  (`create_ticket`, `draft_reply`, `escalate_human`). It cannot invent
  actions.
- Irreversible actions (`refund_payment`, `delete_account`,
  `change_grade`, `send_payment`, `publish_public`) are blocklisted in
  `policy.py` — the agent may propose them, never execute them.
- Human-only commands (`kill`, `resume`, `override`, `undo`) are
  separate CLI entry points; the agent pipeline cannot invoke them.
- The optional LLM hook only re-ranks classification; it has no
  access to actions, policy, or the audit log.

## Confidence thresholds

| Band | Range | Behaviour |
|---|---|---|
| auto-act | ≥ 0.80 | Execute reversible action |
| draft | 0.60 – 0.80 | Draft for human review, never sent |
| escalate | < 0.60 | No action; human takes over |
| irreversible | any | Blocked, human approval required |
| kill switch | any | All actions refused |

Thresholds are constants in `policy.py`, readable and testable.

## Human intervention and escalation

- Low confidence → automatic escalation with the reason logged.
- Irreversible request → blocked + escalated, even at confidence 1.00.
- Any decision can be corrected after the fact with `override`
  (append-only; the original stays on record).
- Kill switch (`ledger kill`) freezes all actions instantly;
  `ledger resume` lifts it. Both are logged.

## Recovery / undo mechanism

- `ledger undo` reverses the most recent reversible action
  (ticket / draft) and marks it `undone`; the reversal is logged.
- Irreversible actions have no undo — which is exactly why the agent
  is never allowed to perform them.
- If the audit log is damaged, `ledger verify` reports the exact
  sequence number where the chain breaks (proven by test
  `test_edited_entry_breaks_the_chain`).

## Disclosure

Every automated decision is labelled as such in the log (`method:
rules` or `llm+rules`, `llm_available: true/false`), so a reviewer can
always tell what the machine decided, how confident it was, and what
evidence it used.
