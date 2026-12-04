"""CSV ingest for carrier shipment exports (one row per shipment)."""

import csv
import io
import re
from datetime import date
from decimal import Decimal

REQUIRED = [
    "shipment_id",
    "ship_date",
    "carrier",
    "service",
    "zone",
    "is_residential",
    "actual_weight_lb",
    "length_in",
    "width_in",
    "height_in",
    "base_charge",
    "fuel_surcharge",
    "residential_surcharge",
    "das_surcharge",
]
MONEY = ["base_charge", "fuel_surcharge", "residential_surcharge", "das_surcharge"]


class IngestError(ValueError):
    pass


_MONEY_RE = re.compile(r"-?\$?(\d{1,3}(?:,\d{3})+|\d+)(\.\d{1,2})?")


def parse_money(raw: str, column: str) -> Decimal:
    s = raw.strip()
    neg = s.startswith("(") and s.endswith(")")
    inner = s[1:-1].strip() if neg else s
    m = _MONEY_RE.fullmatch(inner)
    if not m or (neg and inner.startswith("-")):
        raise IngestError(f"column {column}: invalid money value")
    value = Decimal((m.group(1) + (m.group(2) or "")).replace(",", ""))
    return -value if neg or s.startswith("-") else value


def parse_csv(text: str, tenant_id: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
    if missing:
        raise IngestError(f"missing columns: {', '.join(missing)}")
    rows = []
    for raw in reader:
        line_no = reader.reader.line_num
        try:
            for col in REQUIRED:
                if raw[col] is None:
                    raise IngestError(f"column {col}: missing value")
            money = {k: parse_money(raw[k], k) for k in MONEY}
            rows.append(
                {
                    "shipment_id": raw["shipment_id"].strip(),
                    "tenant_id": tenant_id,
                    "ship_date": date.fromisoformat(raw["ship_date"].strip()),
                    "carrier": raw["carrier"].strip(),
                    "service": raw["service"].strip(),
                    "zone": int(raw["zone"]),
                    "is_residential": raw["is_residential"].strip().lower() in {"true", "1", "y", "yes"},
                    "actual_weight_lb": float(raw["actual_weight_lb"]),
                    "length_in": float(raw["length_in"]),
                    "width_in": float(raw["width_in"]),
                    "height_in": float(raw["height_in"]),
                    **money,
                    "total_charge": sum(money.values(), Decimal("0")),
                }
            )
        except IngestError as exc:
            raise IngestError(f"line {line_no}, {exc}") from exc
        except (ValueError, ArithmeticError) as exc:
            raise IngestError(f"line {line_no}: {exc}") from exc
    return rows
