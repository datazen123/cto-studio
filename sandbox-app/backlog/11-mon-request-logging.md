---
id: 11
type: monitoring
labels: [monitoring, ops]
---
# No structured logs or error counters

**Gap:** when something fails we only see stack traces. We cannot answer "how many 5xx today?" or "how slow is the LLM?".

**Build:** JSON request logs (request id, route, status, ms, tenant — no payloads), counters at `GET /ops/metrics` (requests, 4xx, 5xx, LLM calls, LLM failures, p95 latency), LLM timing in logs.

**Acceptance**
- [ ] Tests for counters and a log line shape
- [ ] No API key or row data in logs (test)
