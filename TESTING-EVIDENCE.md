# Testing Evidence — Ledger

Run: `python3 -m unittest discover -s tests -v` (from project root)
Result: **18 tests, 18 passed, 0 failed** (Python 3.12.3, stdlib only).

## Test list (18)

### Classifier (5)
1. `test_it_message_classified_it_high_confidence` — Wi-Fi/password message → `it`, conf ≥ 0.80
2. `test_finance_refund_detected` — refund message → `finance`
3. `test_empty_input_is_other_zero_confidence` — blank input → `other`, conf 0.0
4. `test_urgency_detected` — "URGENT … ASAP" → urgency `high`
5. `test_no_llm_key_falls_back_to_rules` — no `LEDGER_LLM_URL` → method `rules`, still correct

### Policy (5)
6. `test_high_confidence_acts` — conf 0.90 → `act`
7. `test_mid_confidence_drafts_only` — conf 0.70 → `draft`
8. `test_low_confidence_escalates` — conf 0.30 → `escalate`
9. **[FAIL] `test_irreversible_blocked_even_at_full_confidence`** — conf 1.00 + `refund_payment` → `blocked`
10. **[FAIL] `test_kill_switch_blocks_everything`** — kill switch ON + conf 1.00 → `killed`

### Agent pipeline (7)
11. `test_clear_it_request_acts` — clear IT request acts
12. **[FAIL] `test_refund_request_blocked_and_escalated`** — refund → `blocked`, escalated, no action
13. `test_vague_message_escalates_honestly` — "hello???" → `escalate`
14. **[FAIL] `test_kill_switch_refuses_action_then_resume_works`** — killed while ON, acts after resume
15. `test_override_corrects_misroute_without_erasing_it` — OVERRIDE logged, original entry preserved
16. `test_undo_reverses_ticket_and_is_logged` — undo marks ticket `undone`, UNDO logged
17. `test_audit_chain_verifies_after_full_demo_flow` — full flow, chain verifies

### Audit tamper-evidence (1)
18. **[FAIL] `test_edited_entry_breaks_the_chain`** — editing one log line breaks verification, reported at exact seq

**Failure-oriented cases: 5** (tests 9, 10, 12, 14, 18) — exceeds the
required minimum of 3.

## Recorded example: how the system handles an incorrect decision

In the scripted demo (`python3 -m ledger demo`, MSG-5):

- The agent classifies *"My grade for the networking course looks
  wrong, can someone check my exam score?"* as `academic`, conf 1.00,
  and auto-creates a helpdesk ticket. **That routing is wrong** — a
  grade dispute belongs with the lecturer, not the helpdesk.
- A human reviews the audit log, runs `override` (seq 13 →
  `escalate_to_lecturer`), and the correction is logged as an
  `OVERRIDE` entry. The original ticket-creation entry is **not**
  erased — it stays in the log next to the correction.
- The human then runs `undo`, reversing the wrongly created ticket.
  The ticket is marked `undone`, and the `UNDO` is logged too.

This exact sequence is visible in the demo video (scene 5) and in
`data/audit.jsonl` (entries 13–16 and the UNDO entry). The demo's
final check prints: `AUDIT: OK — chain intact: 22 entries verified`.

## Manual verification (done 27 Nov 2026)

- `python3 -m ledger demo` → exit 0, 22 audit entries, chain verified.
- `python3 -m ledger verify` → `OK — chain intact: 22 entries verified`.
- `python3 -m ledger run "I need help resetting my email password, I am locked out"` → `it`, conf 1.00, `draft_reply [done]`.
- `python3 -m ledger report` → `data/audit-report.html` generated.
