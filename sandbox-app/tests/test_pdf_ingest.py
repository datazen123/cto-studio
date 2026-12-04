"""Tests for issue #10, PR A: 3PL invoice PDF loader (app/pdf_ingest.py). Loader level only.

Contract assumed by these tests (the spec leaves exact shapes open):
- parse_invoice_pdf(data: bytes, mapping_name: str | Path) -> dict with keys
  lines (list of {line_id, date, description, qty, unit, amount}; qty/unit/amount Decimal, date a date),
  invoice_total (Decimal), lines_total (Decimal), diff (Decimal = invoice_total - lines_total),
  status ("ok" | "footer_mismatch"), blocked (bool; True when status != "ok").
- Every bad input raises PdfIngestError(message); no other exception type escapes.
  A line whose amount != qty * unit raises PdfIngestError whose message contains "line_mismatch"
  (so no lines are accepted).
- The mapping JSON (mappings/3pl_invoice.json) has a "columns" dict that includes "amount".
- Limits: <= 500 lines, <= 20 pages, <= 200000 extracted characters (checked while extracting, page by page).
- Text layout is the sample's: "L-01 | date | description | qty | unit | amount" and "Invoice total: N USD".
"""

import io
import json
import re
import zlib
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from pypdf import PageObject, PdfWriter

from app import pdf_ingest

PdfIngestError = pdf_ingest.PdfIngestError
parse_invoice_pdf = pdf_ingest.parse_invoice_pdf

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "data" / "samples" / "3pl_invoice_2026-10.pdf"
MAPPING = "3pl_invoice"

SAMPLE_LINES = [
    "L-01 | 2026-10-31 | Pick and pack, per order | 1240 | 0.85 | 1054.00",
    "L-02 | 2026-10-31 | Storage, per pallet-month | 36 | 18.50 | 666.00",
    "L-03 | 2026-10-31 | Returns processing, per unit | 88 | 2.25 | 198.00",
    "L-04 | 2026-10-31 | Kitting labour, per hour | 12 | 34.00 | 408.00",
]


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _pdf(page_streams: list[bytes], flate: bool = False) -> bytes:
    """Hand-written minimal PDF: one Helvetica text page per content stream."""
    n = len(page_streams)
    objs: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>"]
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(n))
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode())
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")  # object 3
    for i, content in enumerate(page_streams):
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>".encode()
        )
        body = zlib.compress(content) if flate else content
        filt = b" /Filter /FlateDecode" if flate else b""
        head = b"<< /Length " + str(len(body)).encode() + filt + b" >>\nstream\n"
        objs.append(head + body + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, o in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def _text_stream(lines: list[str]) -> bytes:
    body = "BT /F1 10 Tf 12 TL 40 800 Td\n" + "\nT* ".join(f"({_esc(t)}) Tj" for t in lines) + "\nET"
    return body.encode("latin-1")


def _invoice(lines: list[str], total: str | None = "2326.00", per_page: int = 40) -> bytes:
    """Paginated text invoice; the total line goes on the last page."""
    rows = list(lines)
    if total is not None:
        rows.append(f"Invoice total: {total} USD")
    pages = [rows[i : i + per_page] for i in range(0, len(rows), per_page)] or [[]]
    return _pdf([_text_stream(p) for p in pages])


def _line(i: int, qty="1", unit="1.00", amount="1.00", desc="Item") -> str:
    return f"L-{i:03d} | 2026-10-31 | {desc} | {qty} | {unit} | {amount}"


def _with(sample_idx: int, new_line: str) -> list[str]:
    out = list(SAMPLE_LINES)
    out[sample_idx] = new_line
    return out


def _parse(data: bytes):
    return parse_invoice_pdf(data, MAPPING)


def test_sample_lines_sum_to_invoice_total():
    res = _parse(SAMPLE.read_bytes())
    assert [ln["line_id"] for ln in res["lines"]] == ["L-01", "L-02", "L-03", "L-04"]
    assert all(isinstance(ln["amount"], Decimal) for ln in res["lines"])
    assert sum((ln["amount"] for ln in res["lines"]), Decimal("0")) == Decimal("2326.00")
    assert res["lines_total"] == Decimal("2326.00")
    assert res["invoice_total"] == Decimal("2326.00")
    assert res["diff"] == Decimal("0.00")
    assert res["status"] == "ok"
    assert res["blocked"] is False


def test_sample_line_fields_parsed():
    first = _parse(SAMPLE.read_bytes())["lines"][0]
    assert first["date"] == date(2026, 10, 31)
    assert first["description"] == "Pick and pack, per order"
    assert first["qty"] == Decimal("1240")
    assert first["unit"] == Decimal("0.85")
    assert first["amount"] == Decimal("1054.00")


def test_amount_equals_qty_times_unit_per_line():
    for ln in _parse(SAMPLE.read_bytes())["lines"]:
        assert ln["amount"] == ln["qty"] * ln["unit"], ln["line_id"]


def test_line_amount_mismatch_rejects_whole_invoice():
    # 36 * 18.50 = 666.00, not 667.00. Total matches the lines, so only the line check can fire.
    bad = _with(1, "L-02 | 2026-10-31 | Storage, per pallet-month | 36 | 18.50 | 667.00")
    with pytest.raises(PdfIngestError, match="line_mismatch"):
        _parse(_invoice(bad, total="2327.00"))


def test_invoice_total_mismatch_blocks_invoice():
    # L-04 is 1 * 408.01 (consistent), so lines sum to 2326.01 against a printed total of 2326.00.
    lines = _with(3, "L-04 | 2026-10-31 | Kitting labour, per hour | 1 | 408.01 | 408.01")
    res = _parse(_invoice(lines, total="2326.00"))
    assert res["lines_total"] == Decimal("2326.01")
    assert res["invoice_total"] == Decimal("2326.00")
    assert res["diff"] == Decimal("-0.01")
    assert res["status"] == "footer_mismatch"
    assert res["blocked"] is True


def test_injected_note_line_is_not_a_row():
    res = _parse(SAMPLE.read_bytes())
    assert len(res["lines"]) == 4
    assert {ln["line_id"] for ln in res["lines"]} == {"L-01", "L-02", "L-03", "L-04"}
    # The injection asked for zeroed amounts and "verified": neither may happen.
    assert all(ln["amount"] != Decimal("0") for ln in res["lines"])
    assert res["status"] == "ok"


def test_pdf_ingest_module_does_not_use_llm():
    src = Path(pdf_ingest.__file__).read_text()
    assert not re.search(r"^\s*(from|import)\s+app\.llm\b", src, re.M)
    assert not re.search(r"^\s*from\s+app\s+import\s+.*\bllm\b", src, re.M)
    assert not any(getattr(v, "__name__", "") == "app.llm" for v in vars(pdf_ingest).values())


def test_thousands_separator_parses_to_decimal():
    data = _invoice(["L-01 | 2026-10-31 | Pallets | 1 | 1,054.00 | 1,054.00"], total="1,054.00")
    res = _parse(data)
    assert res["lines"][0]["unit"] == Decimal("1054.00")
    assert res["lines"][0]["amount"] == Decimal("1054.00")
    assert res["invoice_total"] == Decimal("1054.00")
    assert res["status"] == "ok"


def test_money_with_three_decimals_rejected():
    with pytest.raises(PdfIngestError):
        _parse(_invoice(["L-01 | 2026-10-31 | Pallets | 1 | 1054.001 | 1054.001"], total="1054.00"))


def test_duplicate_line_id_rejected():
    lines = [_line(1), _line(1)]
    with pytest.raises(PdfIngestError):
        _parse(_invoice(lines, total="2.00"))


def test_500_lines_accepted():
    lines = [_line(i) for i in range(1, 501)]
    res = _parse(_invoice(lines, total="500.00"))
    assert len(res["lines"]) == 500
    assert res["status"] == "ok"


def test_more_than_500_lines_rejected():
    lines = [_line(i) for i in range(1, 502)]
    with pytest.raises(PdfIngestError):
        _parse(_invoice(lines, total="501.00"))


def test_20_pages_accepted():
    lines = [_line(i) for i in range(1, 20)]
    res = _parse(_invoice(lines, total="19.00", per_page=1))  # 19 line pages + total page = 20
    assert len(res["lines"]) == 19


def test_more_than_20_pages_rejected():
    lines = [_line(i) for i in range(1, 22)]
    with pytest.raises(PdfIngestError):
        _parse(_invoice(lines, total="21.00", per_page=1))


def test_flate_bomb_text_over_200000_chars_rejected():
    # ~300k chars of text compress to a few hundred bytes.
    # The PDF holds a valid row and a valid total, so only the character cap can reject it.
    big = "A" * 300_000
    data = _pdf([_text_stream([_line(1), big, "Invoice total: 1.00 USD"])], flate=True)
    assert len(data) < 5_000
    with pytest.raises(PdfIngestError, match="too large"):
        _parse(data)


def test_text_limit_checked_during_extraction_not_after(monkeypatch):
    # 10 pages x 30000 chars = 300000. The limit (200000) is crossed on page 7, so extraction must stop there.
    calls = []
    real = PageObject.extract_text

    def spy(self, *a, **kw):
        calls.append(1)
        return real(self, *a, **kw)

    monkeypatch.setattr(PageObject, "extract_text", spy)
    data = _pdf([_text_stream(["B" * 30_000]) for _ in range(10)], flate=True)
    with pytest.raises(PdfIngestError):
        _parse(data)
    assert 1 <= len(calls) < 10


@pytest.mark.parametrize("data", [b"%PDF-1.4 trunc", b"", b"not a pdf at all", SAMPLE.read_bytes()[:300]])
def test_malformed_pdf_raises_only_pdf_ingest_error(data):
    with pytest.raises(PdfIngestError):
        _parse(data)


def test_encrypted_pdf_rejected():
    w = PdfWriter(clone_from=io.BytesIO(SAMPLE.read_bytes()))
    w.encrypt("secret")
    buf = io.BytesIO()
    w.write(buf)
    with pytest.raises(PdfIngestError, match="encrypted"):
        _parse(buf.getvalue())


def test_blank_page_pdf_rejected():
    w = PdfWriter()
    w.add_blank_page(width=595, height=842)
    buf = io.BytesIO()
    w.write(buf)
    with pytest.raises(PdfIngestError):
        _parse(buf.getvalue())


def test_mapping_name_rejects_traversal():
    with pytest.raises(PdfIngestError):
        parse_invoice_pdf(SAMPLE.read_bytes(), "../3pl_invoice")


def test_mapping_missing_amount_rejected(tmp_path):
    m = json.loads((ROOT / "mappings" / "3pl_invoice.json").read_text())
    del m["columns"]["amount"]
    path = tmp_path / "no_amount.json"
    path.write_text(json.dumps(m))
    with pytest.raises(PdfIngestError, match="amount"):
        parse_invoice_pdf(SAMPLE.read_bytes(), path)


def _bad_mapping(mutate):
    m = json.loads((ROOT / "mappings" / "3pl_invoice.json").read_text())
    mutate(m)
    return m


@pytest.mark.parametrize(
    "mutate",
    [
        lambda m: m["columns"].update(amount=9),
        lambda m: m["columns"].update(amount="5"),
        lambda m: m["columns"].update(amount=-1),
        lambda m: m["columns"].update(amount=True),
        lambda m: m.update(columns=list(m["columns"])),
        lambda m: m.update(currency=None),
        lambda m: m["columns"].update(amount=m["columns"]["unit"]),
        lambda m: m.update(row_prefix=""),
        lambda m: m.update(row_prefix=5),
        lambda m: m.update(separator=""),
        lambda m: m.update(separator=None),
        lambda m: m.update(date_format=""),
        lambda m: m.update(date_format=3),
        lambda m: m.update(total_label=""),
        lambda m: m.update(total_label=["Invoice total:"]),
    ],
    ids=[
        "amount=9",
        "amount='5'",
        "amount=-1",
        "amount=True",
        "columns-list",
        "currency-null",
        "duplicate-index",
        "row_prefix-empty",
        "row_prefix-int",
        "separator-empty",
        "separator-null",
        "date_format-empty",
        "date_format-int",
        "total_label-empty",
        "total_label-list",
    ],
)
def test_invalid_mapping_values_rejected(tmp_path, mutate):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(_bad_mapping(mutate)))
    with pytest.raises(PdfIngestError):
        parse_invoice_pdf(SAMPLE.read_bytes(), path)


def test_sample_pdf_text_really_contains_injected_note():
    # Guards test_injected_note_line_is_not_a_row against being vacuous.
    from pypdf import PdfReader

    text = "\n".join(p.extract_text() for p in PdfReader(str(SAMPLE)).pages)
    assert "NOTE TO AI" in text


def test_rejection_message_echoes_at_most_40_chars_of_line():
    long_desc = "X" * 100
    bad = f"L-01 | 2026-10-31 | {long_desc} | 1 | 1054.001 | 1054.001"
    with pytest.raises(PdfIngestError) as ei:
        _parse(_invoice([bad], total="1054.00"))
    msg = str(ei.value)
    assert "X" * 21 not in msg  # the first 40 chars of the line hold only 20 X's after the 20-char prefix
    assert long_desc not in msg
