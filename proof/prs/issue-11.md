## Fix cross-tenant shipment read and overwrite

Closes #11

### Spec
`GET /shipments/{id}` ignored the caller's tenant, so tenant B could read tenant A's shipment. `POST /ingest/csv` used `INSERT OR REPLACE` on the global `shipment_id` primary key, so tenant B could overwrite A's row and take it over.

- `GET /shipments/{id}` now filters on the caller's tenant (new `shipment_by_id` query). Another tenant's id and an unknown id return the same 404 `{"detail":"not found"}`.
- `POST /ingest/csv` runs one batched ownership check (`shipment_ids_owned_by_others`). If any id belongs to another tenant, the whole file gets 422 with a generic message and nothing is inserted.
- `POST /ingest/csv` now has a 5 MiB streamed body cap (413), and non-UTF-8 input returns 422 instead of 500.
- Audit of every other route: `/shipments`, `/spend/*`, `/budget*`, `/reports/dim-weight` and `/spend/explain` already filter by `tenant_id`, and `/ingest/xlsx` already refused other tenants' ids. Only `get_shipment` and the CSV write path were affected.
- No LLM output is touched, so rule 1 is unaffected. No schema change.

### Tests added (8, in `sandbox-app/tests/test_shipments_tenancy.py`)
- `test_get_shipment_other_tenant_returns_404` (failed before the fix)
- `test_get_shipment_unknown_id_returns_same_404`
- `test_get_shipment_own_tenant_returns_row`
- `test_csv_ingest_refuses_shipment_id_owned_by_other_tenant` (failed before the fix)
- `test_read_routes_never_return_other_tenant_ids`
- Added in review rework: own-tenant re-upload and fresh-id ingest return 200, and an oversize CSV returns 413.

The full suite had 177 passing tests, and ruff was clean, when the implementer last ran it.

### Review verdicts
- **Code review, round 1: REQUEST_CHANGES.**
  - STATUS pointed to a missing PR body file. The file is added in this PR.
  - Per-row ownership lookups (N+1). Fixed with a batched query.
  - Missing positive test. Added.
  - Ingest existence-oracle note. See "Needs human decision".
  - A test that passes trivially on three routes. See below.
- **Code review, round 2: APPROVE.** Remaining minors:
  - `/ingest/xlsx` still does one owner lookup per row. This is pre-existing, so I left it for a follow-up.
  - `test_read_routes_never_return_other_tenant_ids` only checks the string "A-1001" is absent. It should also assert that tenant B still sees its own rows.
- **Security, round 1: FAIL.**
  - Existence oracle on ingest.
  - No CSV byte cap. Fixed with a 5 MiB cap.
  - N+1 owner query. Fixed.
  - Default demo keys. Pre-existing, out of scope.
  - Carrier name reaching the LLM facts. Pre-existing, out of scope.
  - STATUS "open security" count was wrong. Fixed.
- **Security, round 2: PASS.** The batched query is parameterised and the byte cap cannot be bypassed. The remaining low findings:
  - CSV existence oracle. Accepted, see below.
  - The ownership check and the insert are not atomic. This is theoretical under a single event loop, and it only matters if the DB calls move to threads or multiple workers.
  - Test gap, as above.

### Needs human decision
1. **Schema change.** `shipment_id` is a global primary key, so tenant B can learn whether an id exists in tenant A's data (CSV 422 versus 200). It can also pre-claim an id. The real fix is `PRIMARY KEY (tenant_id, shipment_id)`, which needs a migration and is size L. Do you want it as a follow-up?
2. **Rejected CSV rows.** A CSV containing another tenant's id is rejected whole with 422. The xlsx route skips just that row. Which behaviour do you want?

Human time to review: log with `studio_time.py log`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_016PofLeuw7FGtkyfBfzxdrW
