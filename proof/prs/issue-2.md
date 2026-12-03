## Fix: `/spend/by-carrier` drops shipments on the end date

Closes #2

### Spec
`end_date` is documented as inclusive, but the query used `ship_date < $end_date`. Changed to `<=` in `sandbox-app/app/queries.py`. `ship_date` is a `DATE`, so there is no time-of-day issue. `/spend/by-month` is unchanged. Size S.

### Tests added (4, in `sandbox-app/tests/test_api.py`)
- `test_by_carrier_full_month_matches_by_month_row` (failed before the fix)
- `test_end_date_is_inclusive_for_single_day` (failed before the fix)
- `test_by_carrier_sql_transpiles_to_bigquery` (failed before the fix; checks `ship_date <=` in the BigQuery output)
- `test_by_carrier_excludes_other_tenants` (guard, passed before and after)

Full suite: 17 passed. Ruff check and format are clean.

### Review verdicts
**code-reviewer: REQUEST_CHANGES on the first pass**
- [major] STATUS.md was not updated. Fixed in this PR.
- [minor] The BigQuery test only asserts the substring `ship_date <=`. Not changed. The transpile call itself must not raise, and the behavioural tests cover the rest.
- [minor] The backlog acceptance checkboxes are unticked. Not changed.

The query fix itself was judged correct. The reviewer could not run the tests (Bash denied) and read the code instead. I did not run a second review pass. The only blocking finding was the STATUS.md update, and that is in this diff.

### Security verdict
**PASS** for this diff. The query is parameterised, tenant scoping is kept, and no secrets or dependencies changed. Pre-existing findings outside this diff:
- [high] `GET /shipments/{shipment_id}` (`app/main.py:60-65`) has no `tenant_id` filter, so one tenant can read another's shipment. This is likely the seeded issue #11. Needs its own PR.
- [low] The `top_carrier` free text reaches the LLM as quoted JSON data, and CSV-export formula prefixes are not neutralised. Neither is exploitable today.

### Needs human decision
- Confirm that no second review pass is needed after the STATUS.md fix.
- The backlog file says `id: 1` and the GitHub issue is #2. Confirm that is intended.
- Human time to review: log with `studio_time.py log`.
