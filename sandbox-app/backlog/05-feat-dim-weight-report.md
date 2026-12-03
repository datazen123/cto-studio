---
id: 5
type: feature
labels: [feature, rating]
---
# Report: shipments billed on dimensional weight

**Why:** oversized boxes are the cheapest savings to find. Show where dim weight, not actual weight, drove the bill.

**Build:** `GET /reports/dim-weight` → count and spend of shipments where dim weight > actual weight, share of all shipments, and top 10 by excess pounds. Uses `rating.py` (single source of truth).

**Acceptance**
- [ ] Tests on hand-built rows with known answers
- [ ] Depends on issue 2 rounding being correct
