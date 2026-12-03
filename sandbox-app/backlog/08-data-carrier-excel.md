---
id: 8
type: data-source
labels: [data-source, ingest]
---
# New source: carrier invoice workbook (.xlsx)

**Why:** a client's carrier sends a weekly Excel invoice with different column names.

**Build:** a **mapping file** (YAML or JSON) per source: source column → our column, plus transforms (money, date format, Y/N). Generic loader + validation report (rows ok / rows rejected with reasons). No custom code per new source.

**Acceptance**
- [ ] Synthetic sample workbook in `data/samples/`
- [ ] Adding a second mapping needs zero Python changes (test with two mappings)
- [ ] Validation: totals in workbook footer match sum of rows
