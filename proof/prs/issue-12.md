Closes #12

## Spec
JSON request logs (request id, route template, status, ms, tenant; no payloads, headers, query strings or exception text) and an open `GET /ops/metrics` with requests, 4xx, 5xx, LLM calls, LLM failures and p95 latency (nearest rank, last 1000 requests). LLM timing is added to each log line. Counters are per-process and in memory. Every number is computed by code; no LLM output is involved.

Files: `app/ops.py` (new, counters, p95, log, middleware), `app/main.py`, `app/explain.py`, `app/auth.py` (records the mapped tenant name, never the key), `tests/test_ops.py`, `STATUS.md`.

## Tests added
12 test cases (11 functions) in `tests/test_ops.py`: status-class counts, 5xx on handler exception, p95 nearest rank, p95 window of 1000, LLM success and failure counts, log line shape, route template, safe request id, no API key in logs (success and failure paths), no row data in logs (200 and 422). They failed first (`ImportError: app.ops`). Full suite: 189 passed; ruff clean.

## Review verdicts
**Code review: REQUEST_CHANGES, no code defects.** Findings:
- major: `STATUS.md` not updated. Fixed in this PR.
- minor: diff is about 410 lines, mostly tests (249) and the new `ops.py` (155), over the ~300 guideline. Left as is; it is one issue.
- minor: stale docstring in the test file. Fixed.
No further implementer loop was needed.

## Security verdict
**PASS** (low findings only):
- `/ops/metrics` is unauthenticated and exposes global traffic counts (no tenant data).
- Provider errors are re-raised unlogged; don't add `str(exc)` logging.
- Carrier names from ingested files go into LLM facts as quoted data; `verify()` blocks invented numbers.
- Reviewer claimed the route is always "unmatched". I checked this and it is wrong: logs show `/shipments/{shipment_id}` and `/health`. `unmatched` is only used for requests that match no route.

## Needs human decision
- Should `/ops/metrics` require an API key, or stay open like `/health`? Currently open.
- On an LLM outage the 500 behaviour is unchanged. Keep it, or degrade to the template with `verified: false`?
- Are per-process counters acceptable, or does production run several workers that need a shared store?
- Note: `ops.py` adds its own stderr handler and the logger also propagates, so lines can print twice if root logging is configured.

Human time to review: log with `studio_time.py log`.
