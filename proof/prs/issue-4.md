**DRAFT: do not merge. Code review still says REQUEST_CHANGES after 2 loops and security review says FAIL (see below).**

## Fix: CSV ingest rejects money values like "$1,234.50"

Closes #4

### Spec
`sandbox-app/app/ingest.py` now parses money with a strict `parse_money(raw, column)` instead of `Decimal(raw)`. It accepts `$1,234.50`, `1234.50`, ` 12.00 ` and `(3.95)` (accounting negative, so -3.95). Anything else raises `IngestError`, returned as a 422 reading `line N, column <col>: ...`. Size S (140 changed lines, 2 files, plus STATUS and this file).

Choices made without a human, please confirm:
- Accounting negatives are allowed in all four money columns, so a credit can reduce `total_charge`.
- A leading minus (`-3.95`) is still accepted, because the old `Decimal()` accepted it and a stricter parser would break existing exports.
- Rejected on purpose, each pinned by a test: `+12.00`, `.50`, `5.`, `12.345` (more than 2 decimals), `1,23`, `$ 12.00`, `()`, empty, `(-3.95)`, NaN, `1e3`.
- A short row (missing cell) is now a 422 naming line and column, not a 500.
- The line number is the physical file line. For a quoted multi-line field it is the line where the record ends.
- Only money columns name the column in errors. Other parse errors (zone, weight, date) still read `line N: <python message>`.

### Tests added (20 test cases, `sandbox-app/tests/test_ingest.py`; 8 written first, all failing, then 12 added in review rework)
The suite went from 22 to 42 passing. Ruff check and format are clean. Plan-time tests: accepted formats (4), `abc` rejected with column, line and column in message, dollar-formatted row end to end (total 1241.20), credit reduces total (6.05). Rework added: short row, blank line before bad row (line 3), leading minus, and parametrized rejects.

### Review verdicts
Round 1 **code-reviewer: REQUEST_CHANGES**: short row gave a 500, line number was a record index, leading minus regressed, thin reject tests, STATUS.md missing. All fixed.
Round 2 **code-reviewer: REQUEST_CHANGES**. This one reviewed a stale HEAD because my commit had been refused, so its first two findings were already fixed. Its new findings (`+12.00`/`.50`/`5.` now rejected, `(-3.95)` silently accepted, useless test helper) were fixed or documented above.
Round 3 **code-reviewer: REQUEST_CHANGES** (final, loop limit reached):
- [major] `ingest.py` `parse_csv`: a row with more fields than the header is accepted silently. An unquoted `$1,234.50` splits on the comma, shifts the money columns, and `DictReader` puts the extra field under the `None` key. Example row `A1,2026-11-02,C,G,5,true,3.2,12,10,8,$1,234.50,1.55,5.15,0` is accepted with `total_charge` 242.20 instead of 1241.20. Not fixed. Suggested fix: reject any row where `None in raw`, with `line N: expected 14 fields, got 15`, plus a test with an unquoted `$1,234.50` row. This matters because carrier exports with `$1,234.50` may well be unquoted.
- [minor] Non-money parse errors still lack a column name. Not changed.

### Security verdict: FAIL
Findings on code this diff does not change (pre-existing, not fixed here):
- [high] `shipment_id` is a global primary key and ingest uses `INSERT OR REPLACE`, so one tenant can overwrite another tenant's row.
- [high] `GET /shipments/{id}` has no tenant filter.
- [medium] No upload size cap. Inserts are not in one transaction, and `parse_money` does not bound magnitude to `DECIMAL(10,2)`, so a later DB error can leave a partial import.
- [low] Raw cell text is echoed in 422 messages for non-money fields. `float()` accepts NaN and inf. Carrier names reach the LLM prompt as quoted data. No CSV export exists, so formula injection is not exploitable today.
- `parse_money`: no ReDoS and no injection path.

### Needs human decision
- Fix the extra-fields bug in this PR (small, recommended) or split to a new issue. I stopped because the loop limit was reached.
- Is the security FAIL blocking? The high findings predate this change. They look like the seeded issues, but I did not confirm that. They need their own issues.
- Confirm the choices listed under Spec (leading minus, strict rejects, money-only column names).
- The backlog file says `id: 3` and the GitHub issue is #4. Confirm that is intended.
- Human time to review: log with `studio_time.py log`.
