---
id: 7
type: feature
labels: [feature, api]
---
# Monthly budget tracker with projected month-end spend

**Why:** the founder's demo story: "you will overspend by $X this month unless…".

**Build:** `GET /budget?month=2026-11&budget=25000` → spend to date, % of budget used, days elapsed, projected month-end spend (linear run-rate), projected over/under. All math in code; `/budget/explain` lets the LLM describe it.

**Acceptance**
- [ ] Tests with hand-computed run-rate
- [ ] Explanation passes the number verifier
