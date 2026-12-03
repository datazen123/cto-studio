# Incident: CI red on PR branch claude/beautiful-gates-42syje-stress-ci — typo `shipmnets` in weekly spend SQL breaks the API test

Status: open

Impact: Only CI for the `claude/beautiful-gates-42syje-stress-ci` PR is affected. The `api` job fails, so the PR cannot go green. The `web` job passed. No production or customer data is involved; the failure is a DuckDB catalog error in the sandbox app's test suite.

Detected: 2026-12-03 ~23:52:52Z. Source: CI run https://github.com/datazen123/cto-studio/actions/runs/47231319783 (event=pull_request, sha 7bbb4ff), job `api`, step "Tests (includes DuckDB -> BigQuery transpile check)". Triaged with `studio/tools/ci_failure.py`.

Evidence:
```
E       _duckdb.CatalogException: Catalog Error: Table with name shipmnets does not exist!
E       Did you mean "shipments"?
E       LINE 5:         FROM shipmnets
app/main.py:23: CatalogException
FAILED tests/test_api.py::test_spend_by_week_covers_all_shipments - _duckdb.CatalogException: Catalog Error: Table with name shipmnets does not exist!
1 failed, 14 passed, 1 warning in 1.20s
```

Likely cause: The typo is in `sandbox-app/app/queries.py:34` (`FROM shipmnets` inside the `spend_by_week` entry). It was introduced in commit ad2f5b2193128cbfdcfeb2c89fcf0a2532b16114 ("Add weekly spend query"), found with `git log -S shipmnets`. Commit 7bbb4ff ("Add weekly spend endpoint and test") added the `/spend/by-week` route in `sandbox-app/app/main.py` (new lines 51-54), which runs that query, so the new test exercises the broken SQL and fails. The other query entries use `FROM shipments`. The `shipmnets` typo is a transposition of letters, not a missing schema. Based on the log, the typo is the cause. I did not reproduce locally.

Confidence: high

Next step for a human: Fix `sandbox-app/app/queries.py:34` so it reads `FROM shipments`, then re-run CI on the PR. Owner: whoever authored ad2f5b2 / the PR author.
