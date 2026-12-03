# Incident: CI run 47231319783 failed on main after weekly-spend commits, likely from a table-name typo in `spend_by_week`
Status: open
Impact: CI for datazen123/cto-studio is red. The `api` job (lint + pytest) is the likely failure. The weekly spend endpoint `GET /spend/by-week` is broken for any caller who runs it. Other endpoints are not shown to be affected.
Detected: 2026-12-03 (triage time ~23:54 UTC). Source: static review of the commits and workflow in the local worktree. CI run URL: https://github.com/datazen123/cto-studio/actions/runs/47231319783 (not fetched; see Evidence).
Evidence: Not available. The `gh api` GET for run 47231319783 and the job logs was denied by the session permission mode, and local `pytest` was also denied, so no CI log line or test output was read. Source-level evidence only, `sandbox-app/app/queries.py:34`:
```
        FROM shipmnets
```
Compare `sandbox-app/app/queries.py:25` (`        FROM shipments`) and `sandbox-app/app/queries.py:14` (`        FROM shipments`). The table created in `sandbox-app/app/db.py:14` is `CREATE TABLE shipments (`.
Likely cause: Commit `ad2f5b2193128cbfdcfeb2c89fcf0a2532b16114`, file `sandbox-app/app/queries.py:34`. The new `spend_by_week` query reads from `shipmnets` (misspelled). DuckDB has no such table, so the query should raise a catalog error when `/spend/by-week` runs. The new test `test_spend_by_week_covers_all_shipments` in `sandbox-app/tests/test_api.py:53` calls that endpoint, so it should fail. Commit `7bbb4ff` (`sandbox-app/app/main.py:52`, endpoint and test) only wires the broken query in. The exact failing test name and error text are unverified because the log was not read.
Confidence: medium. The typo is certain from the source. That it is the cause of run 47231319783 is inferred, not confirmed from the log. Lint (`ruff`) failure is also possible and is unknown.
Next step for a human: Open the CI run 47231319783 in the Actions UI and confirm which step failed and the exact error. If it is the `shipmnets` typo, fix `sandbox-app/app/queries.py:34` to `FROM shipments` in a PR. Owner: whoever maintains the sandbox-app (the author of `ad2f5b2`).
