import csv
import io
from decimal import Decimal

import pytest

from app.ingest import IngestError, parse_csv, parse_money
from tests.conftest import A

HEADER = [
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


def _csv(*rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(HEADER)
    w.writerows(rows)
    return buf.getvalue()


def _row(sid, base, fuel, resi, das):
    return [sid, "2026-11-02", "Synthetic Carrier Alpha", "Ground", "5", "true", "3.2", "12", "10", "8",
            base, fuel, resi, das]  # fmt: skip


def _parse_money():
    return parse_money


def test_money_accepts_dollar_and_thousands_separator():
    assert _parse_money()("$1,234.50", "base_charge") == Decimal("1234.50")


def test_money_accepts_plain_decimal():
    assert _parse_money()("1234.50", "base_charge") == Decimal("1234.50")


def test_money_accepts_surrounding_whitespace():
    assert _parse_money()(" 12.00 ", "base_charge") == Decimal("12.00")


def test_money_accounting_parens_are_negative():
    assert _parse_money()("(3.95)", "fuel_surcharge") == Decimal("-3.95")


def test_money_rejects_non_numeric_with_column():
    with pytest.raises(IngestError) as exc:
        _parse_money()("abc", "base_charge")
    assert "column base_charge" in str(exc.value)


def test_ingest_error_names_line_and_column():
    text = _csv(
        _row("OK-1", "10.00", "1.00", "0", "0"),
        _row("BAD-1", "10.00", "$1,2x", "0", "0"),
    )
    with pytest.raises(IngestError) as exc:
        parse_csv(text, "tenant-demo-a")
    assert str(exc.value).startswith("line 3, column fuel_surcharge")


def test_ingest_accepts_dollar_formatted_row_end_to_end(client):
    text = _csv(_row("FMT-1", "$1,234.50", "1.55", "5.15", "0"))
    r = client.post("/ingest/csv", content=text, headers=A)
    assert r.status_code == 200, r.text
    got = client.get("/shipments/FMT-1", headers=A).json()
    assert Decimal(str(got["total_charge"])) == Decimal("1241.20")


def test_ingest_credit_reduces_total(client):
    text = _csv(_row("CRD-1", "10.00", "(3.95)", "0", "0"))
    r = client.post("/ingest/csv", content=text, headers=A)
    assert r.status_code == 200, r.text
    got = client.get("/shipments/CRD-1", headers=A).json()
    assert Decimal(str(got["total_charge"])) == Decimal("6.05")


def test_money_leading_minus_is_negative():
    assert _parse_money()("-3.95", "fuel_surcharge") == Decimal("-3.95")


@pytest.mark.parametrize("raw", ["1,23", "12.345", "", "()", "$ 12.00"])
def test_money_rejects_malformed(raw):
    with pytest.raises(IngestError) as exc:
        _parse_money()(raw, "base_charge")
    assert "column base_charge" in str(exc.value)


def test_short_row_names_line_and_column(client):
    text = _csv(_row("OK-1", "10.00", "1.00", "0", "0")[:-2])
    r = client.post("/ingest/csv", content=text, headers=A)
    assert r.status_code == 422, r.text
    assert "line 2" in r.text
    assert "column residential_surcharge" in r.text


def test_line_number_is_physical_line_with_blank_line():
    text = (
        ",".join(HEADER)
        + "\n\n"
        + ",".join(_row("BAD-1", "10.00", "$1,2x", "0", "0")).replace("$1,2x", '"$1,2x"')
        + "\n"
    )
    with pytest.raises(IngestError) as exc:
        parse_csv(text, "tenant-demo-a")
    assert str(exc.value).startswith("line 3, column fuel_surcharge")
