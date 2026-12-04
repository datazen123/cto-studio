"""CSV export for spend-by-carrier rows."""

import csv
import io
from decimal import ROUND_HALF_UP, Decimal

HEADER = ["carrier", "shipments", "total_spend", "avg_cost"]
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_CENT = Decimal("0.01")


def _money(value) -> str:
    text = str(Decimal(str(value)).quantize(_CENT, rounding=ROUND_HALF_UP))
    return "0.00" if text == "-0.00" else text


def _safe_text(value) -> str:
    text = str(value)
    return "'" + text if text.startswith(_FORMULA_PREFIXES) else text


def rows_to_csv(rows: list[dict]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(HEADER)
    for r in rows:
        writer.writerow(
            [_safe_text(r["carrier"]), r["shipments"], _money(r["total_spend"]), _money(r["avg_cost"])]
        )
    return out.getvalue()
