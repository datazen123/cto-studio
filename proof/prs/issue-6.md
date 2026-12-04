# feat: GET /reports/dim-weight — shipments billed on dimensional weight

Closes #6

## Spec
`GET /reports/dim-weight` (tenant-scoped, same date params as `/spend/surcharges`) returns:
`count` and `spend` of shipments where dim weight > billed actual weight, `share_pct` of all shipments in range (1 dp, half-up), and `top` (max 10 by excess pounds, desc; ties by shipment id) with `shipment_id` and `excess_lb`.
Rule lives only in `rating.py`: new `actual_billable_lb` and `dim_excess_lb` (= max(dim − ceil(actual), 0); ties are not counted). Excess is whole billed pounds, matching the invoice. SQL is in the query registry (`queries.dim_weight_rows`). All numbers are computed by code; no LLM involved.
Depends on the dim-weight round-up fix (#3), already on the base branch.

## Tests added (12)
- core: `test_actual_billable_rounds_up`, `test_dim_excess_rounds_actual_up`, `test_dim_excess_tie_is_zero`, `test_dim_excess_zero_when_actual_wins`
- api: counts only dim-billed rows, spend sums, tie not counted, top sorted by excess, top capped at 10, tenant scoped, empty range, share_pct rounds half away from zero
- Tests were committed failing first (11 failed for missing function/route), then implemented. Suite: 62 passed; ruff check and format clean (implementer's run).

## Review verdicts
- code-reviewer round 1: REQUEST_CHANGES — (blocker) STATUS.md not updated; (minor) `share_pct` used half-even rounding (1/16 gave "6.2"). Both fixed (STATUS row; ROUND_HALF_UP plus a test).
- code-reviewer round 2: REQUEST_CHANGES — only real finding was that `proof/prs/issue-6.md` (this file) and the STATUS date did not exist yet; both added afterwards in a docs-only commit. Minor: report loads all in-range rows into Python (fine at synthetic scale; see below). The 2-loop limit was reached, so this is **not re-reviewed**; the human should glance at the final docs commit.
- security-reviewer: **PASS**. Tenant comes from the API key and is bound in the parameterised SQL; no injection, no LLM path, no new dependencies.
  - low: no row cap, so a wide range loads all of the tenant's own rows.
  - low: `nan`/`inf` weights uploaded via CSV would make the report 500 for that tenant only (ingest is pre-existing; not changed here).
  - Pre-existing, out of scope: `GET /shipments/{id}` has no tenant filter (backlog 10); default demo `API_KEYS` in config.

## Needs human decision
- Excess pounds is whole billed pounds (`dim − ceil(actual)`), not the raw difference. Confirm.
- The backlog file says it depends on "issue 2" for rounding; the rounding fix is #3. Fix the issue text.
- `main.py` has another `quantize(Decimal("0.1"))` percentage (~line 124) still on half-even; left alone as out of scope.
- Known limit: Python-side aggregation will need a SQL port for large tenants.

Human time to review: log with `studio_time.py log`.
