---
id: 3
type: bug
labels: [bug, ingest]
---
# CSV ingest rejects money values like "$1,234.50"

**Seen:** carrier exports format money with `$` and thousands separators. Ingest returns 422 `line 2: [<class 'decimal.ConversionSyntax'>]`.

**Expected:** accept `$1,234.50`, `1234.50`, ` 12.00 `, `(3.95)` (accounting negative = credit). Reject anything else with a readable error naming the column.

**Acceptance**
- [ ] Tests for each accepted format and one rejected value
- [ ] Error message names line and column
