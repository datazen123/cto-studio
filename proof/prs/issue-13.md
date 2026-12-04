# refactor: move inline shipments SQL into the query registry

Closes #13

## Spec
Every SQL string in `app/main.py` now lives in `app/queries.py` and is called by name, so the BigQuery transpile test covers it. No behaviour change.
- Added `list_shipments` (same text as the old inline SELECT) and `shipment_insert`, built from a fixed `SHIPMENT_COLUMNS` tuple (16 names, `db.SCHEMA` order).
- `main.py` uses `queries.get(...)` for both.
- Out of scope: `db.py` (CREATE TABLE, COPY, INSERT) still holds SQL.

## Tests added (7)
- `test_main_has_no_inline_sql`, `test_registry_has_list_and_insert_entries`, `test_shipment_columns_match_schema`, `test_list_shipments_bigquery_keeps_tenant_filter` (failed first, now pass)
- `test_shipments_limit_is_capped_at_500`, `test_shipments_limit_floor_is_one`, `test_shipments_ordered_by_ship_date_desc` (characterization; passed before and after)

Full suite: 198 passed. `ruff check` and `ruff format --check` clean.

## Review verdicts
**code-reviewer: APPROVE** (reviewed the working tree; `git diff` was denied to it)
- minor: the transpile test does not check `shipment_insert`, which uses `?` placeholders and DuckDB-only `INSERT OR REPLACE`. Unverified.
- minor: the `# noqa: S608` may be unneeded if ruff's S rules are off.

## Security verdict
**PASS** (reviewed the working tree). SQL values are bound, the column list is a constant, and tenant scoping is kept. Findings below look pre-existing, none introduced here:
- medium: `shipment_owner` has no tenant filter, so the xlsx path confirms whether an id exists in another tenant (existence oracle).
- low: the ownership check and the insert are not in one transaction; `INSERT OR REPLACE` could overwrite under a race.
- low: a row missing a column now raises `KeyError` (500) after earlier rows are inserted. Both parsers set all 16 keys today.
- low, unverified: `csv_export` formula escaping was not fully traced.
- info: no prompt-injection path from PDF text to an LLM.

## Needs human decision
- One behaviour difference: insert values now follow the fixed schema order, not each row's own key order. A row missing a column raises `KeyError`.
- Should `db.py` SQL move to the registry in a follow-up? DDL probably stays a documented exception.
- Should the transpile test skip or check `INSERT OR REPLACE`/`?`?
- The existence-oracle finding is carried over from #11.

Human time to review: log with `studio_time.py log`.
