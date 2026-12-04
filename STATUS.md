# Status

_Last updated: 2026-12-04 by Claude (issue #11 session)_

| Area | State | Note |
|---|---|---|
| Shipped | test product (PR 1), studio (PR 2) | open, not merged |
| Shipped | #2: `/spend/by-carrier` end_date now inclusive | PR body in proof/prs/issue-2.md, not merged |
| Shipped | #3: dim weight now rounds up to the next whole pound | PR body in proof/prs/issue-3.md, not merged |
| Shipped | #5: `GET /spend/surcharges` per-carrier fee breakdown and surcharge share | PR body in proof/prs/issue-5.md, not merged |
| Shipped | #6: `GET /reports/dim-weight` shipments billed on dim weight (count, spend, share, top 10 by excess lb) | PR body in proof/prs/issue-6.md, not merged |
| Shipped | #7: `GET /spend/by-carrier.csv` same filters as JSON, attachment, carrier cells starting `= + - @ tab CR` escaped | PR body in proof/prs/issue-7.md, not merged |
| Shipped | #8: `GET /budget` and `/budget/explain` month-end run-rate projection vs budget (verified explanation) | PR body in proof/prs/issue-8.md, not merged |
| Shipped | #11: `GET /shipments/{id}` tenant-scoped; CSV ingest refuses other tenants' ids | PR body in proof/prs/issue-11.md, not merged |
| Shipped | #12: JSON request logs (id, route template, status, ms, tenant; no payloads) and open `GET /ops/metrics` (requests, 4xx, 5xx, LLM calls/failures, p95) | PR body in proof/prs/issue-12.md, not merged; human to decide whether /ops/metrics needs a key |
| Shipped | #13: shipments SELECT and ingest INSERT moved into `queries.py` (no inline SQL left in main.py; db.py DDL/COPY deferred) | PR body in proof/prs/issue-13.md, not merged |
| Blocked | #4: CSV money formats parsed; draft PR body in proof/prs/issue-4.md. Code review wants an extra-fields fix and security review FAILed on existing tenancy bugs | needs human |
| Blocked | #9: generic `.xlsx` loader + `POST /ingest/xlsx` + JSON mapping (127 tests pass). DRAFT: code review still REQUEST_CHANGES after 2 loops (duplicate ids in one file), security FAIL (zip-bomb limits, CSV path overwrite). Body in proof/prs/issue-9.md | needs human |
| Blocked | #10: 3PL invoice PDF loader only (`app/pdf_ingest.py` + mapping, 168 tests pass); endpoint and DB table deferred to a follow-up PR (planner sized L). DRAFT: security FAIL (no byte cap, text cap checked after full page decompression). Body in proof/prs/issue-10.md | needs human |
| In progress | agent evals; proof run of 12 backlog issues | |
| Blocked | — | |
| **Needs a human** | make the repo private; log review minutes per PR | see README |
| CI on main | — | main has only a README |
| Open security issues | 2 (#9, #10 blocked PRs) | seeded tenant leak fixed in #11; CSV id-existence oracle accepted until a human decides on a composite key |
