# feat: monthly budget tracker with projected month-end spend

Closes #8

## Spec
`GET /budget?month=YYYY-MM&budget=N[&as_of=YYYY-MM-DD]` (auth via `current_tenant`, tenant-scoped through the existing `spend_by_carrier` query, no new SQL). Returns `spend_to_date`, `percent_used` (1 dp), `days_elapsed`, `days_in_month`, `projected_month_end` (linear run-rate: spend × days_in_month ÷ elapsed, multiply first, `Decimal`, half-up to cents), `projected_over_by` (absolute gap) and `direction` (`over`/`under`). `GET /budget/explain` takes the same params; the LLM only receives code-computed facts, and the reply goes through the number verifier with a template fallback. `as_of` defaults to today and is clamped to month end. New pure module `app/budget.py`; budget branch added to `FakeProvider.explain`.
Validation: `month` must be `YYYY-MM` (year 0000 rejected), `budget` > 0, and `as_of` before the month start gives 422.

## Tests added (16, new file `sandbox-app/tests/test_budget.py`)
Hand-computed run-rate (9000 / 10 × 30 = 27000.00, 36.0%, over by 2000.00); half-up rounding (42857.14) and a tie case (0.125 → 0.13); percent to 1 dp; under-budget gap; full past month; shipments after `as_of` excluded; leap-year days; tenant scoping; 422 on bad month/budget/year 0000/`as_of` before month; 401 without key; explain verified with the fake provider; explain falls back when the model invents a number; verifier accepts absolute-overage wording.
Failing first (404) in commit `test: #8 failing tests`. Full suite: 90 passed; ruff check and format clean.

## Review verdicts
- code-reviewer, round 1: **REQUEST_CHANGES**. `month=0000-01` gave a 500 (fixed). `as_of` before the month gave a fabricated 0.00 projection (now 422). The rounding test did not discriminate half-up from half-even (tie test added). One test depended on today's date (fixed). Minor, left as is: `gap == 0` is labelled `under`; the verifier reads `-` in text like "Nov-2026" as a minus sign, which fails closed.
- code-reviewer, round 2: **APPROVE**. Minor: the month regex uses `\d`, which also matches non-ASCII digits, so a fake year can be echoed back. Not fixed; use `[0-9]` in a follow-up.

## Security verdict
- security-reviewer: **PASS** (run on the round-1 diff; the loop only tightened validation). Auth, tenant scoping, parameterised SQL, prompt injection (the LLM sees numbers only) and logs all checked. Low notes: the verifier is a set-membership check, so a model can swap real numbers between labels; no rate limit on the paid LLM call (same as `/spend/explain`); `rejected_numbers` echoes the caller's own values.
- Pre-existing, out of scope, to file separately: `GET /shipments/{id}` has no tenant filter (cross-tenant read); default demo API keys when `API_KEYS` is unset; `/spend/explain` sends carrier names to the LLM as facts. `verify()` also prints round numbers as `3E+4` in `rejected_numbers`.

## Needs human decision
- `as_of` is an addition to the issue's API. I added it so tests do not depend on the clock. Confirm, or say if you want server date only.
- Linear run-rate counts calendar days, not business days.
- A zero gap is labelled `under`. Do you want an `on_budget` direction?

Human time to review: log with `studio_time.py log`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_016PofLeuw7FGtkyfBfzxdrW
