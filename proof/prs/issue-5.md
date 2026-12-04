## Feature: surcharge breakdown by carrier

Closes #5

### Spec
New `GET /spend/surcharges` (same params and defaults as `/spend/by-carrier`). Per carrier it returns base, fuel, residential, das, total (sum of the four parts) and `surcharge_share_pct`. All numbers are computed in SQL by the `spend_surcharges` query in `sandbox-app/app/queries.py`. Share is `ROUND(100*(fuel+resi+das)/NULLIF(total,0),1)`, 0.0 when there are no surcharges. Tenant scoped, end date inclusive. No LLM involved. Size S.

### Tests added (6, in `sandbox-app/tests/test_api.py`)
All failed first (5 with 404, 1 with KeyError), now pass. Full suite: 49 passed. Ruff check and format clean.
- `test_surcharge_parts_sum_to_carrier_total`
- `test_surcharge_share_is_pct_of_total`
- `test_surcharges_end_date_inclusive`
- `test_surcharges_exclude_other_tenants`
- `test_surcharge_share_is_zero_without_surcharges`
- `test_surcharges_sql_transpiles_to_bigquery`

### Review verdicts
**code-reviewer: APPROVE**
- [minor] `test_surcharge_share_is_zero_without_surcharges` uses a 1000.00 base, so the `NULLIF`/`COALESCE` zero-total branch is never exercised. Not changed; an all-zero shipment test would cover it.
(A first review run covered the wrong commit range because a Bash call was refused. It was discarded and redone on `c6b207e..HEAD`.)

### Security verdict
**PASS.** Auth via `current_tenant`, tenant from the server-side key map, all SQL values bound as parameters, aggregates only, no LLM call, no new dependencies.
Pre-existing, not in this diff:
- [high] `get_shipment` in `main.py` has no tenant filter (cross-tenant read by shipment ID). Needs its own issue.
- [low] Default API keys `demo-key-a`/`demo-key-b` in `config.py` when `API_KEYS` is unset.

### Needs human decision
- Open a separate issue for the `get_shipment` tenant bug.
- Add the all-zero-carrier test now, or accept the minor finding?
- The backlog file says `id: 4` and the GitHub issue is #5. Confirm that is intended.
- This branch is based on the #4 branch, which is blocked. Merge order matters.
- Human time to review: log with `studio_time.py log`.
