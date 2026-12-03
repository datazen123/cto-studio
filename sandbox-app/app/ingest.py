"""CSV ingest for carrier shipment exports (one row per shipment)."""

import csv
import io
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


def parse_csv(text: str, tenant_id: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
    if missing:
        raise IngestError(f"missing columns: {', '.join(missing)}")
    rows = []
    for line_no, raw in enumerate(reader, start=2):
        try:
            money = {k: Decimal(raw[k]) for k in MONEY}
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
        except (ValueError, ArithmeticError) as exc:
            raise IngestError(f"line {line_no}: {exc}") from exc
    return rows
