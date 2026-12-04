## Per issue (measured)

| # | Type | $ | Agent min | Lines + | Tests added | Review loops | Sec. first pass | Decisions for human | CI |
|---|---|---|---|---|---|---|---|---|---|
| 2 | bug | 0.29 | 2.0 | 175 | 4 | 1 | PASS | 3 | success |
| 3 | bug | 0.31 | 2.1 | 103 | 6 | 1 | — | 3 | success |
| 4 | bug | 0.61 | 5.5 | 288 | 21 | 4 | FAIL | 5 | success |
| 5 | feature | 0.38 | 3.5 | 225 | 6 | 1 | PASS | 5 | success |
| 6 | feature | 0.62 | 4.8 | 304 | 12 | 2 | PASS | 4 | success |
| 7 | feature | 0.45 | 3.6 | 267 | 10 | 2 | PASS | 2 | success |
| 8 | feature | 0.73 | 5.7 | 441 | 16 | 2 | PASS | 3 | success |
| 9 | data source | 1.11 | 11.0 | 750 | 14 | 3 | FAIL | 4 | success |
| 10 | data source | 0.98 | 11.4 | 668 | 30 | 3 | FAIL | 6 | success |
| 11 | security | 0.54 | 5.7 | 290 | 5 | 2 | FAIL → PASS | 2 | success |
| 12 | monitoring | 0.63 | 5.9 | 557 | 12 | 1 | PASS | 4 | success |
| 13 | refactor | 0.45 | 4.4 | 202 | 7 | 1 | PASS | 4 | success |

**Totals:** 12 issues · **$7.10** model cost · **65 agent-minutes** · 4,270 lines added · 143 tests added · 45 decisions raised for the human.
**Per issue:** $0.59 and 5.5 agent-minutes on average.
**Over the ~300-line small-PR rule:** 5 of 12 (issues #6, #8, #9, #10, #12).

## Cost by model (all issues)

| Model | $ | Input tok | Cache-read tok | Output tok |
|---|---|---|---|---|
| claude-sonnet-5-5 | 6.76 | 940,221 | 13,051,930 | 247,744 |
| claude-haiku-5-5 | 0.34 | 918,630 | 3,389,900 | 378,916 |

## Agent evals (cheapest passing model chosen)

| Case | Haiku | Sonnet | Opus | Chosen |
|---|---|---|---|---|
| planner-issue-2 | ✅ $0.004, 19s | ✅ $0.047, 13s | ✅ $0.144, 27s | **haiku** |
| code-reviewer-planted-bug | ✅ $0.006, 19s | ✅ $0.080, 19s | ✅ $0.215, 37s | **haiku** |
| security-reviewer-pdf-injection | ✅ $0.006, 32s | ✅ $0.049, 24s | ❌ $0.132, 32s | **haiku** |
| security-reviewer-tenant-leak | ✅ $0.006, 29s | ✅ $0.077, 23s | ✅ $0.213, 46s | **haiku** |
| ops-watcher-ci-failure | ✅ $0.003, 15s | ✅ $0.045, 9s | ✅ $0.129, 19s | **haiku** |
| founder-explainer-weekly | ✅ $0.002, 5s | ✅ $0.027, 3s | ✅ $0.063, 9s | **haiku** |
| connector-excel-profile | ✅ $0.007, 33s | ✅ $0.077, 22s | ✅ $0.193, 48s | **haiku** |

## Total model spend of the proof (measured)

| Item | Runs | $ |
|---|---|---|
| Agent evals (all runs incl. re-runs) | 22 | 1.63 |
| 12 issues, final runs | 12 | 7.10 |
| Failed / stalled issue attempts | 2 | 0.42 |
| Stress test 3 (ops-watcher, 4 attempts) | 4 | 0.01 |
| **Total measured** | 40 | **9.17** |

Not measured: the orchestrating session that built the studio and ran this proof, and one research subagent (160,208 tokens). The issue #3 run interrupted by a container restart reported no cost.
