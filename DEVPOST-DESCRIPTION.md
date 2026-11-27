# Devpost Submission Description — Ledger (paste-ready)

## Project name
**Ledger — an Accountable Campus Support Agent**

## Tagline
Action is easy. Accountability is the build.

## Description (paste into Devpost "Description")

A campus helpdesk receives hundreds of student messages a day: forgotten
Wi-Fi passwords, double tuition payments, broken projectors, grade
disputes. A plain chatbot answers them all the same way — and when it
gets one wrong, nobody can explain why.

**Ledger is a support-triage agent that never acts without showing its
work.** Every incoming message goes through three typed, inspectable
decisions — CLASSIFY, ROUTE, ACT — and every decision is written to a
hash-chained audit log that anyone can verify.

- **It acts when it is sure.** A clear Wi-Fi question (confidence 1.00)
  is answered immediately.
- **It refuses what it must not do.** A refund request is blocked even
  at confidence 0.86 — refunds are irreversible, so only a human may
  approve them.
- **It escalates honestly.** A vague "hello???" is not guessed at; it
  goes to a human with the reason logged.
- **It fails honestly, on the record.** In the demo the agent misroutes
  a grade dispute to the helpdesk. A human corrects it — and the
  correction is logged *without erasing the mistake*. The wrong ticket
  is then undone, also logged.
- **It can be stopped.** One command — the kill switch — freezes every
  action until a human lifts it.

**How it works:** a rule-based classifier (explainable, deterministic,
works fully offline) scores category, confidence and urgency; an
optional LLM hook may re-rank the category but can never inflate
confidence by more than +0.1, and falls back to rules when absent. A
policy layer turns confidence into act / draft / escalate / blocked /
killed. The executor only runs reversible actions from a closed
allow-list. The audit log is SHA-256 hash-chained: edit any line and
verification breaks — proven by an automated test.

**Built with:** Python 3, standard library only. No dependencies, no
API keys, no cost. 18 automated tests pass, including 5 failure-oriented
cases (irreversible blocked at full confidence, kill switch, tampered
log detection, and more).

**Track:** 5 — Agent Infrastructure (also touches Track 1, Learning &
Proof: every triaged request becomes evidence of how the system
decides).

## What to fill in Devpost (fields)

| Devpost field | Value |
|---|---|
| Project name | Ledger — an Accountable Campus Support Agent |
| Tagline | Action is easy. Accountability is the build. |
| Description | (text above) |
| Demo video | `video/demo.mp4` — upload to YouTube (unlisted) and paste the link; video is 1:59, slides + narration, no face/voice of the participant |
| Source code / GitHub | Upload this pack to GitHub (parent step — see checklist) and paste the repo URL |
| Team | Raihan Pratama (solo) — Politeknik Caltex Riau |
| Built with | Python (standard library only) |
| Decision map | `DECISION-MAP.md` (5 typed decisions) — link the repo file or paste a summary |
| Accountability layer | `ACCOUNTABILITY-LAYER.md` — link the repo file |
| Testing evidence | `TESTING-EVIDENCE.md` — 18 tests, 5 failure-oriented + recorded incorrect-decision example |

## Judging criteria — how Ledger maps

- **30% Works beyond the demo:** real CLI + demo + verifiable audit log + HTML report; works with unselected input (`ledger run "any message"`).
- **25% Solves a real task:** campus helpdesk triage — a genuine daily workflow.
- **25% Fails honestly:** refund blocked, vague message escalated, misroute corrected on the record, tamper-evident log.
- **20% Shows the work:** every decision typed with evidence; decision map, accountability layer, and test evidence included.
