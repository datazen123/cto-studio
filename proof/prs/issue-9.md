# DRAFT: feat: carrier invoice workbook (.xlsx) loader driven by a mapping file

Closes #9

**Draft: not ready to merge.** Code review is still REQUEST_CHANGES after the 2 allowed loops, and security review is FAIL. See "Needs human decision".

## Spec
`POST /ingest/xlsx?mapping=<name>` takes the raw .xlsx body (5 MB cap), auth via `current_tenant`. A generic loader `app/xlsx_ingest.py` applies a JSON mapping from `sandbox-app/mappings/<name>.json` (source header → canonical column, constants, date format, Y/N, money). No Python per source. Mapping names are limited to `[a-z0-9_]`; mapping keys are validated against the canonical columns. Returns `rows_ok`, `rejected[]` (row, field, reason) and a `footer` check (`rows_total`, `footer_total`, `diff`, status), all money computed in `Decimal` by code. Good rows load, bad rows are rejected with reasons (partial load). Formulas are rejected, float cells go through `Decimal(repr(v))`, and `inf`/`nan` and >2 dp money are rejected. A shipment id owned by another tenant is rejected rather than overwritten. No LLM involved. No new dependencies. The sample workbook `data/samples/carrier_delta_invoice_2026-10.xlsx` already existed (synthetic).

## Tests added (about 37, new file `sandbox-app/tests/test_xlsx_ingest.py`)
Sample row mapping, total = sum of parts, footer mismatch (−2.00 on the sample) and match, bad row rejected not the whole file, parenthesised credits, formulas, datetime cells, a second mapping with different headers and date format and no Python change, missing source column, tenant from caller not workbook, traversal 422, endpoint insert, cross-tenant id refused, same-tenant re-upload, inf/nan, mid-sheet footer label, mapping validation, strict Y/N, zone, money precision.
Failing first (collection error) in commit `test: #9 failing tests`. Full suite: 127 passed; ruff check and format clean.

## Review verdicts
- code-reviewer round 1: **REQUEST_CHANGES**. Cross-tenant overwrite via `INSERT OR REPLACE` (fixed: guard and test); footer mismatch still loads (kept, see decisions); inf/nan, mid-sheet footer label, unvalidated mapping keys (fixed).
- code-reviewer round 2: **REQUEST_CHANGES**. Missing required mapping columns gave a 500, lax Y/N, float zone truncation, `row: None`, >2 dp money (all fixed).
- code-reviewer round 3: **REQUEST_CHANGES** (loop limit reached, not fixed):
  - [major] Duplicate `shipment_id` inside one file is not detected: both count in `rows_ok` and the footer, but only the last is stored.
  - [minor] Malformed XML inside the zip is not caught and gives a 500.
  - [minor] The same-tenant re-upload test does not check the stored row.

## Security verdict
- security-reviewer: **FAIL**.
  - [high] `/ingest/csv` shares `_insert_shipments` and has no owner check, so one tenant can overwrite another's row (pre-existing, but the helper is now shared).
  - [high] The 5 MB cap is on compressed bytes only: no zip-bomb or row/column cap, all rows are held in memory, and the work runs on the event loop.
  - [low] The rejection reason reveals that an id exists under another tenant; a lookup-then-insert race; a leading-space formula (`"  =X"`) passes the check; `defusedxml` not confirmed.
  - Checked OK: tenant from `current_tenant` only, mapping name regex and traversal, parameterised SQL with column names from a fixed list, no secrets, no logs, no LLM.
- Pre-existing, out of scope: `GET /shipments/{id}` has no tenant filter (#11).

## Needs human decision
- A footer mismatch (the sample is −2.00 off) loads the rows and flags it. Review wanted it to block the load. Which do you want?
- Partial load (good rows in, bad rows listed) or all-or-nothing like the CSV path?
- JSON mappings, not YAML, to avoid a new dependency. OK?
- Follow-ups to schedule: duplicate-id rejection, zip-bomb limits (sum of uncompressed sizes, row/column caps, threadpool), and a conditional upsert shared by CSV and xlsx.

Human time to review: log with `studio_time.py log`.

🤖 Generated with [Claude Code](https://claude.ai/code)

https://claude.ai/code/session_016PofLeuw7FGtkyfBfzxdrW
