---
id: 1
type: bug
labels: [bug, api]
---
# Spend by carrier drops shipments on the end date

**Seen:** `/spend/by-carrier?start_date=2026-03-01&end_date=2026-03-31` returns less spend than March in `/spend/by-month`.

**Expected:** `end_date` is inclusive (the endpoint docs say so). Totals for a full month must equal the month row.

**Acceptance**
- [ ] Test: by-carrier for a full month equals by-month for that month (shipment count and spend)
- [ ] SQL still transpiles to BigQuery
