---
id: 12
type: refactor
labels: [refactor]
---
# Move inline SQL into the query registry

**Why:** `main.py` has inline SQL for shipments routes, so the BigQuery transpile test does not cover it.

**Build:** every SQL string lives in `queries.py`; routes call by name. No behaviour change.

**Acceptance**
- [ ] `grep -n "SELECT" app/main.py` is empty
- [ ] All existing tests pass unchanged
