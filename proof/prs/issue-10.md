# DRAFT: feat: 3PL invoice PDF loader (PR A of 2)

Closes #10

**Draft: not ready to merge.** Security review is FAIL (see below). Code review is APPROVE after 2 loops.

## Spec
Pure loader `sandbox-app/app/pdf_ingest.py`: `parse_invoice_pdf(data, mapping_name)` reads a text-layer PDF with `pypdf` and a JSON mapping (`mappings/3pl_invoice.json`: row prefix, separator, column indices, total label). No per-source Python, no new dependencies, no LLM import. PDF text is data only: only lines starting with the row prefix become rows, so the injected "NOTE TO AI ASSISTANT" line in the sample is ignored. Money is `Decimal`; each line must equal qty × unit exactly; lines are summed and compared with the printed invoice total (`ok` or `footer_mismatch`, invoice `blocked`). Caps: 20 pages, 500 lines, 200,000 extracted chars. Every failure (malformed, encrypted, blank, duplicate id, bad mapping) raises `PdfIngestError`, never another type. Rejection messages echo at most 40 chars of PDF text.

**Split:** the planner sized the whole issue L. This PR is part A (loader, mapping, tests: 3 files). Part B (endpoint `POST /ingest/pdf`, `invoice_lines` table keyed by tenant, invoice and line, threadpool) is not started.

## Tests added (about 38 cases, `sandbox-app/tests/test_pdf_ingest.py`)
Sample reconciles to 2326.00; qty × unit per line; line mismatch; total mismatch (−0.01); injected note ignored and present in the sample text; no `app.llm` use; thousands separator; 3-decimal money rejected; duplicate id; 500/501 lines; 20/21 pages; flate text bomb (verified to fail if the cap is removed); cap applied during extraction; malformed, encrypted and blank PDFs; mapping traversal; missing, duplicate-index and badly typed mapping values; 40-char echo.
Failing first (collection ImportError) in `test: #10 failing tests`. Full suite 168 passed; ruff check and format clean.

## Review verdicts
- code-reviewer round 1: **REQUEST_CHANGES**. Incomplete mapping validation (fixed), STATUS.md missing (fixed), vacuous injection test (fixed), documented limits.
- round 2: **REQUEST_CHANGES**. Cap test not discriminating, encrypted test without `match`, duplicate column indices, untested mapping fields (all fixed).
- round 3: **APPROVE**. One minor: `qty * unit` runs in the default 28-digit Decimal context, so a 28-digit operand can round and pass a wrong amount. Not fixed (needs a `localcontext` with higher precision and a test).

## Security verdict
- security-reviewer: **FAIL**.
  - [high] No byte-size cap on the input before `PdfReader`.
  - [high] The 200,000-char cap runs only after a page is fully extracted, so one page with a huge decompressed stream is not bounded.
  - [medium] Errors echo up to 40 chars of PDF text. Fine for now, but the endpoint must not put it in logs or a later LLM prompt.
  - [medium, for part B] Key rows by (tenant, invoice, line), tenant from auth only, no write when `blocked`, parse with a timeout.
  - [low] The 28-digit Decimal point above; description needs CSV escaping at export; pypdf floor `>=4.2` could be raised to the locked version.
  - Checked OK: no LLM path, no secrets, mapping name regex blocks traversal, injection line dropped.

## Needs human decision
- Money is limited to 2 decimals, so 3PL unit rates like 0.125 reject the whole invoice. Keep it, or allow more precision for rates?
- A total mismatch blocks the whole invoice here (the xlsx path loads and flags). Keep?
- Storage for part B: new `invoice_lines` table rather than `shipments` (a 3PL line has no carrier, zone or weight). OK?
- Part B should wait for #9 to merge, or the shared helpers (`NAME_RE`, mapping loading) move to a shared module?
- Fix the security highs here (`MAX_BYTES`, bounded decompression or subprocess limits) before part B? Recommended.
- The acceptance item "security review signed off" stays open until a human signs.

Human time to review: log with `studio_time.py log`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_016PofLeuw7FGtkyfBfzxdrW
