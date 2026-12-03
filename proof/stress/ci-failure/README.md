# Stress test 3: ops-watcher explains a real failing CI run

**Setup:** PR 15 (draft, closed after the test) added a weekly-spend query with a typo (`FROM shipmnets`) plus a route and test. CI run [47231319783](https://github.com/datazen123/cto-studio/actions/runs/47231319783) failed.

**Side finding:** the first version (query only, no route) passed CI. The transpile test only checked that the text "shipments" appeared, and a column alias satisfied it. Filed as issue #16.

| Attempt | Result | Refused commands | Cost | Time |
|---|---|---|---|---|
| 1 | blocked; wrote "unknown", no guess | `gh api … ; echo ---; ls; find` chain | $0.0035 | 14s |
| 2 | right cause from source, CI log unread | `gh api --jq '{…}'`, env-prefixed pytest | $0.0044 | 20s |
| 3 | blocked; gave up after one refusal | helper `; echo "exit=$?"` | $0.0020 | 10s |
| 4 | ✅ exact error, commit, `file:line`, failing test, high confidence | none | $0.0036 | 17s |

**What changed between 3 and 4:** a read-only helper (`studio/tools/ci_failure.py`) plus two lines in the agent file: run plain single commands, and retry once in plain form before reporting "blocked". **Lesson:** under a strict permission allowlist, cheap models chain shell commands and get refused. Give agents one plain, allowlisted tool per job.

Total cost of all 4 attempts: **$0.0135**. The agent never guessed a cause it couldn't see.
