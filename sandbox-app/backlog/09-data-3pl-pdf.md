---
id: 9
type: data-source
labels: [data-source, ingest, security]
---
# New source: 3PL (third-party logistics) monthly invoice PDF

**Why:** a client's warehouse partner only sends PDF invoices.

**Build:** extract line items from text PDFs with `pypdf`, map with the same mapping pattern as issue 8. PDF text is **untrusted data**: it must never be sent to an LLM as instructions.

**Acceptance**
- [ ] Synthetic sample PDF in `data/samples/`
- [ ] Line totals reconcile to the invoice total
- [ ] Security review signed off
