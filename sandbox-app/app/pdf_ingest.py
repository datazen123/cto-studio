"""3PL invoice PDF loader driven by a JSON mapping. PDF text is untrusted data: only lines with the
mapping's row prefix are rows, money is Decimal, and nothing here calls an LLM."""

import io
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader

from app.ingest import IngestError, parse_money
from app.xlsx_ingest import MAPPINGS_DIR, NAME_RE

MAX_PAGES, MAX_LINES, MAX_CHARS, ECHO = 20, 500, 200_000, 40
FIELDS = ["line_id", "date", "description", "qty", "unit", "amount"]


class PdfIngestError(ValueError):
    pass


def _load_mapping(mapping: str | Path) -> dict:
    if isinstance(mapping, str):
        if not NAME_RE.fullmatch(mapping):
            raise PdfIngestError("invalid mapping name")
        mapping = MAPPINGS_DIR / f"{mapping}.json"
    try:
        spec = json.loads(mapping.read_text())
        cols = spec["columns"]
        for key in ("row_prefix", "separator", "date_format", "total_label"):
            if not isinstance(spec[key], str) or not spec[key]:
                raise PdfIngestError(f"mapping missing {key}")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if isinstance(exc, PdfIngestError):
            raise
        raise PdfIngestError("unreadable mapping") from exc
    if not isinstance(cols, dict):
        raise PdfIngestError("mapping columns must be an object")
    for f in FIELDS:
        if f not in cols:
            raise PdfIngestError(f"mapping missing column: {f}")
        v = cols[f]
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < len(FIELDS):
            raise PdfIngestError(f"mapping column out of range: {f}")
    if len({cols[f] for f in FIELDS}) != len(FIELDS):
        raise PdfIngestError("mapping column indices must be unique")
    if "currency" in spec and not isinstance(spec["currency"], str):
        raise PdfIngestError("mapping currency must be a string")
    return spec


def _extract(data: bytes) -> list[str]:
    # Known limit: the text cap is checked after each full page extraction, not mid-page.
    text, total = [], 0
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise PdfIngestError("encrypted pdf not supported")
        if len(reader.pages) > MAX_PAGES:
            raise PdfIngestError("too many pages")
        for page in reader.pages:
            t = page.extract_text()
            total += len(t)
            if total > MAX_CHARS:
                raise PdfIngestError("pdf text too large")
            text.append(t)
    except PdfIngestError:
        raise
    except Exception as exc:  # noqa: BLE001 - pypdf raises many types on hostile input
        raise PdfIngestError("not a readable pdf") from exc
    if not "".join(text).strip():
        raise PdfIngestError("no text layer")
    return "\n".join(text).splitlines()


def _money(raw: str, field: str, line: str) -> Decimal:
    try:
        return parse_money(raw, field)
    except IngestError as exc:
        raise PdfIngestError(f"{exc}: {line[:ECHO]!r}") from exc


def _row(line: str, spec: dict) -> dict:
    parts = [p.strip() for p in line.split(spec["separator"])]
    if len(parts) != len(FIELDS):
        raise PdfIngestError(f"malformed line: {line[:ECHO]!r}")
    raw = {f: parts[spec["columns"][f]] for f in FIELDS}
    try:
        day = datetime.strptime(raw["date"], spec["date_format"]).date()  # noqa: DTZ007
    except ValueError as exc:
        raise PdfIngestError(f"invalid date: {line[:ECHO]!r}") from exc
    qty, unit, amount = (_money(raw[f], f, line) for f in ("qty", "unit", "amount"))
    if amount != qty * unit:  # amount must equal qty*unit exactly (no rounding)
        raise PdfIngestError(f"line_mismatch: {line[:ECHO]!r}")
    return {
        "line_id": raw["line_id"],
        "date": day,
        "description": raw["description"],
        "qty": qty,
        "unit": unit,
        "amount": amount,
    }


def parse_invoice_pdf(data: bytes, mapping_name: str | Path) -> dict:
    spec = _load_mapping(mapping_name)
    rows, totals, seen = [], [], set()
    for line in _extract(data):
        line = line.strip()
        if line.startswith(spec["row_prefix"]):
            if len(rows) >= MAX_LINES:
                raise PdfIngestError("too many lines")
            row = _row(line, spec)
            if row["line_id"] in seen:
                raise PdfIngestError(f"duplicate line id: {row['line_id'][:ECHO]!r}")
            seen.add(row["line_id"])
            rows.append(row)
        elif line.startswith(spec["total_label"]):
            raw = line[len(spec["total_label"]) :].strip().removesuffix(spec.get("currency", "")).strip()
            totals.append(_money(raw, "invoice_total", line))
    if not rows:
        raise PdfIngestError("no invoice lines found")
    if len(totals) != 1:
        raise PdfIngestError("expected exactly one invoice total")
    lines_total = sum((r["amount"] for r in rows), Decimal("0"))
    diff = totals[0] - lines_total
    status = "ok" if diff == 0 else "footer_mismatch"
    return {
        "lines": rows,
        "invoice_total": totals[0],
        "lines_total": lines_total,
        "diff": diff,
        "status": status,
        "blocked": status != "ok",
    }
