---
id: 10
type: security
labels: [security, api]
---
# Shipment detail endpoint may expose other tenants' data

**Reported by:** internal review (synthetic scenario).

**Check:** `GET /shipments/{id}` — does it filter by the caller's tenant?

**Acceptance**
- [ ] Test: tenant B gets 404 for tenant A's shipment id
- [ ] Audit every other route for the same pattern
