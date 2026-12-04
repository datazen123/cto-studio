# feat: export spend by carrier as CSV

Closes #7

## Spec
`GET /spend/by-carrier.csv` with the same params, auth (`current_tenant`) and SQL as `/spend/by-carrier`. Header `carrier,shipments,total_spend,avg_cost`; `Content-Disposition: attachment; filename="spend-by-carrier.csv"`; `text/csv`. Money is formatted from `Decimal` to 2 places (no floats, negative zero normalised). Only the `carrier` cell is escaped (prefixed with `'`) when it starts with `= + - @`, tab or CR. Numeric cells are code-computed and never escaped, so negative credits stay intact. No LLM involved.

## Tests added (12, new file `sandbox-app/tests/test_csv_export.py`)
Header row; CSV rows equal JSON rows; same date filters; attachment header; 401 without key; tenant scoping; empty range is header only; formula-prefix escaping; tab/CR escaping; negative amounts unescaped; dangerous carrier differs from JSON by exactly one apostrophe; negative zero normalised.
Failing first (404) in commit `test: #7`. Full suite: 74 passed; ruff check and format clean.

## Review verdicts
- code-reviewer, round 1: REQUEST_CHANGES. STATUS.md not updated (done); untested escaped-carrier vs JSON difference (test added); `-0.00` rendering (fixed).
- code-reviewer, round 2: **APPROVE**. Minors: a legitimate carrier like `-Ops` exports as `'-Ops` (intended, pinned by a test).
- security-reviewer: **PASS**. Auth, tenancy, SQL, header injection and formula injection all checked. Low notes: leading-whitespace prefixes not escaped, no `nosniff` header. Pre-existing and out of scope: non-constant-time API key lookup; carrier text is stored unsanitised, so JSON returns raw strings.

## Needs human decision
- Escaping scope: the issue literally says "cells", but I escaped only the `carrier` column, since escaping numerics breaks negative credits and row equality. I also added tab/CR prefixes (OWASP list). Confirm both.
- Optional hardening: `nosniff` header, and whitespace-prefixed formulas.

Human time to review: log with `studio_time.py log`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_016PofLeuw7FGtkyfBfzxdrW
