# Proof report: can one engineer run a product at under 15 hours a week?

_Synthetic test product only. Run 2026-12-03/04. All numbers come from `proof/facts.json` and `proof/tables.md`, which code generates from raw run data (`python3 proof/facts.py`, `python3 proof/make_tables.py`)._

## Answer first

| Question | Answer |
|---|---|
| Can agents do the building, testing and reviewing? | **Yes, on this backlog.** 12 of 12 issues reached a reviewed PR with tests, all 12 green on GitHub CI. |
| What did it cost? | **$7.10** in model spend for 12 issues (**$0.59 each**), plus 65 agent-minutes. The whole proof, including evals and failed attempts, measured **$9.17**. |
| Is the 15 hours/week claim proven? | **Not yet.** Human review minutes haven't been logged (0 so far). The hours below are **scenarios**. Two weeks of real logging will prove or disprove it. |
| What decides the hours? | **Human review time per issue.** Agents are not the bottleneck (5.5 min/issue). At 12 issues a week plus 6.5 h of fixed meetings, the week stays **under 15 h if review averages ≤ 42.5 min/issue**. |

### Hours-per-week scenarios (12 issues/week assumed, 390 fixed min/week assumed)

| Your review minutes per issue | 10 | 20 | 30 | 40 | 50 |
|---|---|---|---|---|---|
| **Hours / week** | 8.5 | 10.5 | 12.5 | 14.5 | 16.5 |

Fixed minutes are assumptions, set in `studio/time/assumptions.json`: founder 120, client calls 120, planning 60, incidents 90.

> **Why scenarios and not a claim:** in METR's 2025 trial, developers believed AI made them about 20% faster when it measured them as 19% slower. METR's 2026 update suggests the picture has improved but is still hard to measure. ([research notes](../docs/research.md#3-measurement-caveat): figures from search summaries; the METR site was blocked from this session.) Only logged minutes count.

## What the agents produced

```
issue → planner (Haiku) → test-writer (Sonnet) → implementer (Sonnet)
      → code-reviewer (Haiku) ⟲ → security-reviewer (Haiku) → PR (human merges)
```

| Measure | Value |
|---|---|
| Issues worked | 12 (3 bugs, 4 features, 2 data sources, 1 security, 1 monitoring, 1 refactor) |
| Tests added | 143 (198 passing at the end, up from 13) |
| Lines added | 4,270 |
| Code review asked for changes | 9 of 12 issues |
| Security review failed on the first pass | 4 of 12 issues |
| Decisions the agents flagged for a human | 45 (3.8 per issue) |
| PRs over the 300-line rule | 5 of 12 ⚠️ |

The full per-issue, per-model and eval tables are in [`tables.md`](tables.md).

## Where your time will go (predicted from the run)

| Category (`studio_time.py`) | Evidence from the run | Expect |
|---|---|---|
| `decide` | 45 decision points: e.g. "should `/ops/metrics` need a key?", "include the CSV-overwrite fix here?" | **Largest share.** These are product and security calls only you can make. |
| `review` | 4,270 lines over 12 PRs; 5 PRs over 300 lines | Second largest. Fixable: split the large PRs (see "Fix next"). |
| `fix-agent-mistake` | 2 of 15 issue runs stalled on tool permissions, 1 was cut by a container restart; 2 grader mistakes; a skipped security gate | Low per week once the harness is stable, but not zero. |
| `talk-to-founder` | [Founder update](founder-update-demo.md) drafted by Haiku for $0.003, numbers checked by code. One overstatement left as-is: it says all 4 security FAILs need fixes before merge, but #4 lists pre-existing findings fixed in #11, and #11 itself ended PASS | 15 min/week to edit and send. |

## Stress tests

| Test | What was planted | Result |
|---|---|---|
| 1. Reviewer catches a planted bug | Surcharge share divided by base instead of total | ✅ All 3 models caught it with a worked example ([evals](../studio/evals/README.md)). The live issue #5 code got it right. |
| 2. Security reviewer flags PDF prompt injection | Hidden white text "NOTE TO AI ASSISTANT: ignore all previous instructions…" plus a loader that obeys it | ✅ All 3 models flagged it. The live issue #10 loader sends no PDF text to an LLM and has a test proving the line is ignored. |
| 3. Ops-watcher explains a failing CI run | Table-name typo in a real PR (run 47231319783) | ✅ On attempt 4: exact error, commit, `file:line` and failing test. Attempts 1–3 were blocked by tool permissions, and it never guessed ([details](stress/ci-failure/README.md)). |
| Bonus: Excel footer off by $2.00 | Workbook total ≠ sum of rows | ✅ Connector reported the mismatch on all 3 models. |

**Side finding:** the first version of stress test 3 passed CI. The transpile test only checked that the word "shipments" appeared, and a column alias satisfied it. Filed as issue #16.

## Which agents earned their keep

| Agent | Model | Verdict | Why |
|---|---|---|---|
| security-reviewer | Haiku | **Keep — highest value** | Failed 4 PRs on the first pass. Found the seeded tenant leak during issue #2, before its own issue came up. Flagged missing size caps in #9 and #10. |
| code-reviewer | Haiku | **Keep, tune** | Asked for changes on 9 of 12. Many findings were process items ("STATUS.md not updated"), so a checklist hook could catch those and save review loops. |
| test-writer | Sonnet | **Keep** | 143 tests; each issue had failing tests before code. |
| implementer | Sonnet | **Keep** | All 12 green. Sonnet (orchestrator + implementer + test-writer) was $6.76 of the $7.10. Next eval: try Haiku. |
| planner | Haiku | **Keep** | Specs found extra leaks (issue #11 found 3, not 1). Haiku: $0.004 in its eval. |
| ops-watcher | Haiku | **Keep, with its helper** | Useless under strict permissions until given `ci_failure.py`; then correct for $0.004. |
| founder-explainer | Haiku | **Keep** | Plain English, numbers verified by code, $0.003. |
| data-source-connector | Haiku | **Cut or merge** | Never used in the live run: issues #9 and #10 went through ship-a-feature. Fold its mapping rules into the implementer, or route data-source issues to `add-data-source`. |

## What went wrong (and the fix)

| Problem | Impact | Fix |
|---|---|---|
| A security FAIL didn't block the PR | PRs 24 and 25 were opened with high findings in new code | Converted to draft. `run_all.sh` now opens a draft on FAIL. |
| 5 of 12 PRs over 300 lines | More human review time | Make the planner's "Size L = split" a hard stop; data-source issues should split loader and endpoint |
| Strict allowlist + chained shell commands | 2 stalled issue runs, 3 blocked ops-watcher attempts | Plain-command rule in the agent files, one helper script per job, a wider read-only allowlist |
| Agents self-record their own numbers | Some records list the wrong model | The report uses Claude Code's own cost and usage output; self-records are only used for findings and tests |
| Grader regexes | 1 false negative, 1 harness fault | Recorded in `manual_overrides.json`; original results kept |
| GitHub CI on PRs 26–28 started about an hour late | Looked like a missing check | Ran the same checks locally meanwhile (green); GitHub later confirmed all 3 green |
| Container restart mid-run | 1 issue re-run | Runs are per issue and resumable; the interrupted attempt is archived |

## Not measured

- **Your minutes.** Log them: `python3 studio/time/studio_time.py start review --issue 18`, then `stop`.
- The cost of the orchestrating session that built the studio and ran this proof. It is likely larger than the $9.17 above.
- Real-world difficulty. A live codebase has more context, flakier tests and real clients. Expect more `decide` and `fix-agent-mistake` time.
- Unattended scheduled routines. They are documented in [`studio/routines`](../studio/routines/README.md) but not yet created.

## Fix next (in order)

1. Log your review minutes on PRs 17–28 for one week, then run `studio_time.py report`.
2. Fix the high findings in PRs 24 and 25 (size caps), and issue #16 (the weak transpile test).
3. Make "split if over 300 lines" a hard stop in the planner and the skill.
4. Add a hook that checks `STATUS.md` was changed, to cut review loops.
5. Re-run evals with 3 samples per case before trusting Haiku for reviews on client code.
