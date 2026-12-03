---
id: 6
type: feature
labels: [feature, api]
---
# Export spend by carrier as CSV

**Why:** finance teams want a file for their spreadsheet.

**Build:** `GET /spend/by-carrier.csv` with the same filters; header row; `Content-Disposition: attachment`.

**Acceptance**
- [ ] CSV rows equal JSON endpoint rows (test)
- [ ] Cells starting with `= + - @` are escaped (CSV injection)
