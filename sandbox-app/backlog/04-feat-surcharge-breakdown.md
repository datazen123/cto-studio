---
id: 4
type: feature
labels: [feature, api]
---
# Surcharge breakdown by carrier

**Why:** clients ask "how much of my bill is fees, not freight?"

**Build:** `GET /spend/surcharges` → per carrier: base, fuel, residential, DAS (delivery area surcharge), total, and surcharge share of total (%), computed in SQL.

**Acceptance**
- [ ] Per-carrier parts sum to that carrier's total (test)
- [ ] Tenant scoped; date range like by-carrier (inclusive end)
- [ ] Query registered in `queries.py` and transpiles
