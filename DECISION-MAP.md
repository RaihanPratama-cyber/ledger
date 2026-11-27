# Decision Map — Ledger

The hackathon requires at least three typed, inspectable decisions.
Ledger has five. Each one is written to the audit log with its inputs,
its evidence, and its outcome.

## D1 — CLASSIFY (rules; optional LLM re-rank)

- **Type:** classification + scoring.
- **Input:** raw student message (stored only as a SHA-256 hash).
- **Method:** deterministic keyword scoring per category
  (academic / finance / it / facilities / other), confidence =
  top score ÷ total score, urgency from urgency words.
  If `LEDGER_LLM_URL` is set, an LLM may re-rank the category, but it
  can raise confidence by at most +0.1 — the LLM never overrides the
  evidence. If the LLM is absent or fails, rules decide and the
  fallback is logged.
- **Why rules first:** the decision must be explainable in the audit
  log ("'wifi' → it (+3)") and reproducible offline. An LLM alone
  cannot give that. The LLM is used only where language understanding
  adds value — re-ranking an ambiguous message — never for permission
  or safety decisions.

## D2 — ROUTE (policy / structured rules)

- **Type:** routing / permission check.
- **Input:** classification + proposed action.
- **Method:** pure policy rules (`policy.py`): confidence thresholds
  (auto-act ≥ 0.80, draft ≥ 0.60, else escalate), irreversible-action
  blocklist, kill-switch check. No ML, no LLM — safety rules must be
  deterministic and reviewable.
- **Why rules:** a routing decision that can change with model
  sampling is not auditable. Thresholds are constants a human can
  read, test, and change.

## D3 — ACT (structured execution)

- **Type:** action execution.
- **Input:** routed decision.
- **Method:** the executor only runs actions from an allow-list and
  only reversible ones (`create_ticket`, `draft_reply`). Each execution
  records status `done` with its payload summary. Refused actions are
  logged as `refused` with the reason — a refusal is a decision too.
- **Why structured, not LLM:** the action surface is closed. The agent
  cannot invent a new action type, so there is no prompt-injection path
  from a student message to an arbitrary action.

## D4 — OVERRIDE (human judgment)

- **Type:** human correction of a past decision.
- **Input:** audit sequence number + corrected action + human id.
- **Method:** append-only. The original entry is never edited or
  deleted; the correction is a new `OVERRIDE` entry linked to it by
  sequence number, preserving the original details.
- **Why append-only:** accountability means the mistake stays visible.
  The recorded demo example: MSG-5 (grade dispute) was auto-routed to
  a helpdesk ticket; a human corrected it to the lecturer. Both the
  error and the fix are in the log.

## D5 — UNDO / KILL SWITCH (human control)

- **Type:** recovery + emergency stop.
- **Input:** human command (`undo`, `kill`, `resume`).
- **Method:** `undo` reverses the most recent reversible action and
  marks it `undone` (logged as `UNDO`). `kill` sets a policy flag that
  makes every subsequent ROUTE return `killed` until `resume`.
- **Why separate from the agent:** the agent cannot kill-switch or
  undo itself. Control stays with a human by construction.

## Decision flow (summary)

```
CLASSIFY (rules/LLM) ──▶ ROUTE (policy) ──▶ ACT (allow-list) ──▶ audit log
        ▲                                                        │
        └──────── OVERRIDE / UNDO / KILL SWITCH (human) ◀───────┘
```
