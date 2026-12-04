"""Generic .xlsx ingest driven by a JSON mapping (mappings/*.json). Money is Decimal; no formulas."""

import io
import json
import math
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string
from openpyxl.utils.exceptions import InvalidFileException

from app.ingest import MONEY, REQUIRED, IngestError, parse_money

MAPPINGS_DIR = Path(__file__).resolve().parent.parent / "mappings"
NAME_RE = re.compile(r"[a-z0-9_]+")
FLOATS = ["actual_weight_lb", "length_in", "width_in", "height_in"]
TRUE = {"true", "1", "y", "yes"}
FALSE = {"false", "0", "n", "no", ""}
CENT = Decimal("0.01")


def _load_mapping(mapping: str | Path | dict) -> dict:
    if isinstance(mapping, dict):
        return mapping
    if isinstance(mapping, str):
        if not NAME_RE.fullmatch(mapping):
            raise IngestError("invalid mapping name")
        mapping = MAPPINGS_DIR / f"{mapping}.json"
    if not mapping.is_file():
        raise IngestError("unknown mapping")
    return json.loads(mapping.read_text())


def _validate_mapping(spec: dict) -> None:
    for key in REQUIRED:
        if key not in spec["columns"] and key not in spec.get("constants", {}):
            raise IngestError(f"mapping missing required column: {key}")
    for key in spec["columns"]:
        if key not in REQUIRED:
            raise IngestError(f"unknown canonical column: {key}")
    for key in spec.get("constants", {}):
        if key in MONEY:
            raise IngestError(f"money column not allowed in constants: {key}")
        if key not in REQUIRED:
            raise IngestError(f"unknown canonical column in constants: {key}")


def _money(v: object, field: str) -> Decimal:
    if isinstance(v, bool):
        raise IngestError("invalid money value")
    if isinstance(v, int | float):
        if isinstance(v, float) and not math.isfinite(v):
            raise IngestError("invalid money value")
        d = Decimal(repr(v)) if isinstance(v, float) else Decimal(v)
        q = d.quantize(CENT)
        if q != d:
            raise IngestError("invalid money value")
        return q
    if isinstance(v, str):
        return parse_money(v, field)
    raise IngestError("invalid money value")


def _convert(field: str, v: object, date_format: str) -> object:
    if field in MONEY:
        return _money(v, field)
    if field == "ship_date":
        try:
            if isinstance(v, datetime):
                return v.date()
            if isinstance(v, date):
                return v
            return datetime.strptime(str(v).strip(), date_format).date()  # noqa: DTZ007
        except ValueError as exc:
            raise IngestError("invalid date") from exc
    if field == "zone":
        if isinstance(v, float) and not v.is_integer():
            raise IngestError("invalid value")
        return int(v)  # type: ignore[call-overload]
    if field in FLOATS:
        f = float(v)  # type: ignore[arg-type]
        if not math.isfinite(f):
            raise IngestError("invalid value")
        return f
    if field == "is_residential":
        if isinstance(v, bool):
            return v
        t = str(v).strip().lower()
        if t in TRUE or t in FALSE:
            return t in TRUE
        raise IngestError("invalid value")
    return str(v).strip()


def _cell(row: tuple, i: int):
    return row[i] if i < len(row) else None


def load_xlsx(mapping: str | Path | dict, data: bytes, tenant: str) -> dict:
    spec = _load_mapping(mapping)
    _validate_mapping(spec)
    try:
        ws = load_workbook(io.BytesIO(data), read_only=True).worksheets[0]
    except (BadZipFile, InvalidFileException, KeyError, IndexError) as exc:
        raise IngestError("not a valid xlsx file") from exc
    rows, rejected, headers = [], [], {}
    footer_spec = spec.get("footer")
    footer_raw, footer_found = None, False
    start = spec["header_row"]
    all_rows = list(enumerate(ws.iter_rows(min_row=start), start=start))
    last_n = max((n for n, r in all_rows if n > start and any(c.value is not None for c in r)), default=None)
    for n, row in all_rows:
        if n == start:
            headers = {c.value: i for i, c in enumerate(row) if c.value is not None}
            for src in spec["columns"].values():
                if src not in headers:
                    raise IngestError(f"missing source column: {src}")
            continue
        first = _cell(row, 0)
        if footer_spec and first is not None and first.value == footer_spec["label"]:
            if n == last_n:
                footer_found = True
                footer_raw = _cell(row, column_index_from_string(footer_spec["column"]) - 1)
                break
            reason = "footer label before end of data"
            rejected.append({"row": n, "field": "shipment_id", "reason": reason})
            continue
        if all(c.value is None for c in row):
            continue
        out: dict = {}
        for field, src in spec["columns"].items():
            c = _cell(row, headers[src])
            v = c.value if c is not None else None
            reason = None
            if (c is not None and c.data_type == "f") or (isinstance(v, str) and v.startswith("=")):
                reason = "formula not allowed"
            elif v is None or (isinstance(v, str) and not v.strip()):
                reason = "missing value"
            else:
                try:
                    out[field] = _convert(field, v, spec["date_format"])
                except IngestError as exc:
                    reason = str(exc)
                except (ValueError, TypeError, ArithmeticError):
                    reason = "invalid value"
            if reason:
                rejected.append({"row": n, "field": field, "reason": reason})
                break
        else:
            out.update(spec.get("constants", {}))
            out["tenant_id"] = tenant
            out["_row"] = n
            out["total_charge"] = sum((out[k] for k in MONEY), Decimal("0"))
            rows.append(out)
    rows_total = sum((r["total_charge"] for r in rows), Decimal("0"))
    footer: dict = {"status": "no_footer", "rows_total": rows_total, "footer_total": None, "diff": None}
    if footer_found:
        try:
            if footer_raw is None or footer_raw.data_type == "f":
                raise IngestError("unreadable footer")
            total = _money(footer_raw.value, "footer")
            diff = total - rows_total
            footer.update(footer_total=total, diff=diff)
            footer["status"] = "footer_ok" if diff == 0 else "footer_mismatch"
        except IngestError:
            footer["status"] = "footer_unreadable"
    return {"rows": rows, "rows_ok": len(rows), "rejected": rejected, "footer": footer}
