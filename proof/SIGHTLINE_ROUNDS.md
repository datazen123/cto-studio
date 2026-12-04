# Sightline rounds: research → improve → blind test → feed back into the studio

_Run 2026-12-04. Synthetic data only. All scores are offline: no LLM (large language model) key was available, so Sightline's AI column mapper was never measured. Sightline is an invoice-audit engine; code computes every refund, AI only explains._

## Answer first

| Question | Answer |
|---|---|
| Did Sightline get better? | **Yes, but only on files like ones we had already looked at.** Dev pack 0 → 10 of 16 planted errors, all 9 checked amounts exact. |
| Do the gains hold on a fresh blind pack? | **No, for audits: 0 of 15.** Every unseen layout was still rejected. **Yes, for tampering:** the new detector flagged the hidden "ignore all previous instructions" line in the unseen pack. |
| Did the studio agents do the improving? | **Not the part that moved the score.** 6 agent PRs (#7, #11 in 4 slices, #14; about 2,700 lines, $10.89) moved the blind score 0 → 0. About 40 lines written while debugging against the failing files moved it to 10/16. |
| What changed in the studio? | A **metric gate** (before/after number in every PR), a **reproduce-first** step, and a **blind-pack author**. On its first run (issue #8) the gate showed a real, specific gain. |

## Scores

| Step | Dev pack R1 (16 errors) | Blind pack R2 (15 errors, new author) | Seeded evals |
|---|---|---|---|
| Baseline | 0/16, all 3 files rejected | 0/15 | parcel 10/10, CRE (commercial real estate) 4/4 |
| #7 column-by-content (agents) | 0/16 | — | unchanged |
| #11 tolerant parsing, 4 slices (agents) | 0/16 | — | unchanged |
| #14 header vocabulary, 3 rounds (agents) | 0/16 | 0/15 | unchanged |
| Orchestrator fixes, debugging against failing files | **10/16**, precision 0.71, amounts 9/9 | **0/15** | unchanged |
| #8 tamper detector (agents + metric gate) | injection flagged 0 → 1 | **injection flagged** | unchanged |

R1 was blind until its failures were read while fixing #11/#14. From then on it is a dev pack, now in the repo at `eval/packs/parcel_dev_r1`.

## Why the agents did not move the number

```
issue text ─► planner ─► tests the agents wrote ─► code ─► review ─► green PR
                                   ▲
              never saw a real file fail; optimised for their own tests
```

Each agent round was well reviewed: the security reviewer caught a regex that could hang on crafted input, and the code reviewer blocked value-only column guessing that would have produced false refunds. The work was correct; it was aimed at the wrong target. The fix in the studio is to put the number inside the loop.

## What the studio now does (cto-studio PR 30)

| Added | Proven by |
|---|---|
| `metric_gate.py`: baseline before code, before/after table in the PR, `regressed` blocks, `no measured gain` → draft | #8: `injection_flagged` 0 → 1, nothing worse, verdict "improved" |
| Reproduce-first step for metric issues | The 0 → 10/16 jump came from reading real failures |
| `blind-pack-author` + `make-blind-pack` | 2 packs built, each with an independent checker that passed |
| Line-sum guard pattern (in Sightline) | Turned 22 false refund findings into an honest "can't read this file" |

## Cost

| Item | Cost |
|---|---|
| Studio agent runs (#7, #11 ×5, #14 ×3, #8) | $13.41, measured by Claude Code |
| Research and blind-pack authors, orchestration | not measured (ran inside the orchestrating session) |
| Install studio into Sightline | under 1 s plus about 3 min of config |

## Marketability (honest)

| Claim you can make | Claim you cannot make yet |
|---|---|
| Every refund is computed by code, and amounts were exact on every caught error (9/9) | "Reads any carrier's invoice." It does not offline: 0/15 on unseen layouts |
| Flags invoices carrying hidden instructions aimed at AI tools, including wording it had not seen | Real-model accuracy; no LLM key was available |
| Refuses a file it can't reconcile instead of guessing | Any recovery rate: research figures (1–5% of spend) are vendor claims, unverified |

**Product implication:** onboarding a new client's carrier format is a setup step, not automatic. Two options:
- **Per-carrier mapping profiles:** confirmed once by a person, then reused and always validated.
- **The LLM mapper:** already built and gated by the same validation, but unmeasured here.

Measure the LLM mapper on R2 before deciding.

## Open (needs a human)

1. Merge decisions: Sightline PRs 13, 15–21 (12 recommended closed); cto-studio PR 30.
2. Add an LLM key as a repository secret, then re-score R2 with the AI mapper.
3. #8 slice B (spotlighting prompts), #9 (3PL warehouse invoices) and #10 (email intake) were not started.
4. Make both repositories private.
