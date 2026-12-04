"""Tests for issue #9: generic, mapping-driven XLSX ingest (app/xlsx_ingest.py).

Contract assumed by these tests (the spec leaves exact shapes open):
- load_xlsx(mapping, data, tenant) -> dict with keys
  rows (canonical row dicts), rows_ok (int), rejected (list of {row, field, reason}),
  footer ({status, rows_total, footer_total, diff}, money as Decimal).
- `mapping` is a mapping name (str, resolved under mappings/), a Path to a JSON file, or a dict.
- Mapping JSON keys: header_row (1-based), date_format, constants, columns
  (canonical column -> source header), footer ({label, column}; label is matched in column A).
- Row numbers in `rejected` are 1-based worksheet rows.
"""

import io
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import Workbook

from app.ingest import IngestError
from app.xlsx_ingest import load_xlsx
from tests.conftest import A, B

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "samples" / "carrier_delta_invoice_2026-10.xlsx"
URL = "/ingest/xlsx"
TENANT_A = "tenant-demo-a"

DELTA_HEADERS = ["Trk No", "Ship Dt", "Svc Lvl", "Zn", "Resi?", "Wt (lb)", "L", "W", "H",
                 "Transport $", "Fuel $", "Resi $", "DAS $"]  # fmt: skip


def _delta_row(sid="SYNX-1001", dt="10/02/2026", base="$10.40", fuel="$1.61", resi="$5.15", das="$0.00"):
    return [sid, dt, "GRND", 5, "Y", 3.2, 12, 10, 8, base, fuel, resi, das]


def _workbook(rows, footer="$1,289.50", headers=DELTA_HEADERS, footer_col=14, extra_cols=None):
    """Same layout as the sample: title row, blank row, header on row 3, data from row 4."""
    wb = Workbook()
    ws = wb.active
    ws.append(["SYNTHETIC DATA - test invoice"])
    ws.append([])
    ws.append(list(headers))
    for r in rows:
        ws.append(list(r))
    ws.append([])
    if footer is not None:
        last = ["TOTAL"] + [None] * (footer_col - 2) + [footer]
        ws.append(last)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _load(data, tenant=TENANT_A, mapping="carrier_delta"):
    return load_xlsx(mapping, data, tenant)


def _by_id(result):
    return {r["shipment_id"]: r for r in result["rows"]}


def test_maps_sample_row_to_canonical_columns():
    res = _load(SAMPLE.read_bytes())
    r = _by_id(res)["SYNX-1001"]
    assert r["ship_date"] == date(2026, 10, 2)
    assert r["base_charge"] == Decimal("10.40")
    assert r["fuel_surcharge"] == Decimal("1.61")
    assert r["residential_surcharge"] == Decimal("5.15")
    assert r["das_surcharge"] == Decimal("0.00")
    assert r["total_charge"] == Decimal("17.16")
    assert r["is_residential"] is True
    assert r["tenant_id"] == TENANT_A


def test_total_is_sum_of_money_parts():
    r = _by_id(_load(SAMPLE.read_bytes()))["SYNX-1004"]
    assert r["base_charge"] == Decimal("1034.10")
    assert r["total_charge"] == Decimal("1199.54")


def test_footer_mismatch_reported():
    res = _load(SAMPLE.read_bytes())
    assert res["rows_ok"] == 4
    assert res["rejected"] == []
    assert res["footer"]["rows_total"] == Decimal("1289.50")
    assert res["footer"]["footer_total"] == Decimal("1287.50")
    assert res["footer"]["diff"] == Decimal("-2.00")
    assert res["footer"]["status"] == "footer_mismatch"
    assert len(res["rows"]) == 4  # mismatch still loads the rows


def test_footer_match_passes():
    rows = [
        _delta_row("SYNX-1001"),
        _delta_row("SYNX-1002", base="$48.90", fuel="$7.58", resi="$0.00"),
        _delta_row("SYNX-1003", base="$6.25", fuel="$0.97", das="$3.95"),
        _delta_row("SYNX-1004", base="$1,034.10", fuel="$160.29"),
    ]
    res = _load(_workbook(rows, footer="$1,289.50"))
    assert res["rows_ok"] == 4
    assert res["footer"]["diff"] == Decimal("0.00")
    assert res["footer"]["status"] == "footer_ok"


def test_bad_row_rejected_not_whole_file():
    rows = [_delta_row("SYNX-2001"), _delta_row("SYNX-2002", dt="13/02/2026"), _delta_row("SYNX-2003")]
    res = _load(_workbook(rows))
    assert res["rows_ok"] == 2
    assert set(_by_id(res)) == {"SYNX-2001", "SYNX-2003"}
    # SYNX-2002 is the second data row: header on row 3, so worksheet row 5.
    assert res["rejected"] == [{"row": 5, "field": "ship_date", "reason": "invalid date"}]


@pytest.mark.parametrize("das", ["($3.95)", -3.95])
def test_credit_in_parentheses_is_negative(das):
    res = _load(_workbook([_delta_row("SYNX-3001", base="$10.00", fuel="$0.00", resi="$0.00", das=das)]))
    assert res["rejected"] == []
    r = _by_id(res)["SYNX-3001"]
    assert r["das_surcharge"] == Decimal("-3.95")
    assert r["total_charge"] == Decimal("6.05")


def test_formula_cell_is_rejected():
    rows = [_delta_row("SYNX-4001", fuel="=SUM(B1:B3)"), _delta_row("SYNX-4002")]
    res = _load(_workbook(rows))
    assert res["rows_ok"] == 1
    assert set(_by_id(res)) == {"SYNX-4002"}
    assert res["rejected"] == [{"row": 4, "field": "fuel_surcharge", "reason": "formula not allowed"}]


def test_datetime_cell_accepted():
    res = _load(_workbook([_delta_row("SYNX-5001", dt=datetime(2026, 10, 2, 0, 0))]))
    assert res["rejected"] == []
    assert _by_id(res)["SYNX-5001"]["ship_date"] == date(2026, 10, 2)


def test_second_mapping_needs_no_python_change(tmp_path):
    echo = {
        "header_row": 1,
        "date_format": "%d.%m.%Y",
        "constants": {"carrier": "Synthetic Carrier Echo"},
        "columns": {
            "shipment_id": "Tracking",
            "ship_date": "Date",
            "service": "Service",
            "zone": "Zone",
            "is_residential": "Home?",
            "actual_weight_lb": "Weight",
            "length_in": "Len",
            "width_in": "Wid",
            "height_in": "Hgt",
            "base_charge": "Freight",
            "fuel_surcharge": "Fuel",
            "residential_surcharge": "Home Fee",
            "das_surcharge": "Remote Fee",
        },
        "footer": {"label": "TOTAL", "column": "M"},
    }
    path = tmp_path / "carrier_echo.json"
    path.write_text(json.dumps(echo))
    wb = Workbook()
    ws = wb.active
    ws.append(list(echo["columns"].values()))
    ws.append(["ECHO-1", "02.10.2026", "STD", 4, "N", 2.0, 6, 6, 6, "$12.00", "$1.20", "$0.00", "$0.00"])
    ws.append(["TOTAL"] + [None] * 11 + ["$13.20"])
    buf = io.BytesIO()
    wb.save(buf)
    res = load_xlsx(path, buf.getvalue(), TENANT_A)
    r = _by_id(res)["ECHO-1"]
    assert r["ship_date"] == date(2026, 10, 2)
    assert r["total_charge"] == Decimal("13.20")
    assert r["carrier"] == "Synthetic Carrier Echo"
    assert res["footer"]["status"] == "footer_ok"


def test_missing_source_column_fails_fast():
    headers = [h for h in DELTA_HEADERS if h != "Transport $"]
    row = _delta_row()
    del row[9]  # drop the Transport $ cell too
    with pytest.raises(IngestError, match=r"^missing source column: Transport \$$"):
        _load(_workbook([row], headers=headers))


def test_tenant_comes_from_caller_not_workbook():
    headers = DELTA_HEADERS + ["tenant_id"]
    rows = [_delta_row("SYNX-6001") + ["tenant-demo-b"]]
    res = _load(_workbook(rows, headers=headers, footer=None), tenant="tenant-demo-a")
    assert {r["tenant_id"] for r in res["rows"]} == {"tenant-demo-a"}
    res_b = _load(_workbook(rows, headers=headers, footer=None), tenant="tenant-demo-b")
    assert {r["tenant_id"] for r in res_b["rows"]} == {"tenant-demo-b"}


def test_mapping_name_rejects_traversal(client):
    r = client.post(URL, params={"mapping": "../carrier_delta"}, content=SAMPLE.read_bytes(), headers=A)
    assert r.status_code == 422, r.text


def test_endpoint_inserts_for_caller_tenant(client):
    r = client.post(URL, params={"mapping": "carrier_delta"}, content=SAMPLE.read_bytes(), headers=A)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["rows_ok"] == 4
    assert body["rejected"] == []
    got = client.get("/shipments/SYNX-1001", headers=A)
    assert got.status_code == 200
    assert Decimal(str(got.json()["total_charge"])) == Decimal("17.16")
    assert got.json()["tenant_id"] == TENANT_A


def test_endpoint_refuses_shipment_id_owned_by_another_tenant(client):
    ok = client.post(URL, params={"mapping": "carrier_delta"}, content=SAMPLE.read_bytes(), headers=A)
    assert ok.status_code == 200
    before = client.get("/shipments/SYNX-1001", headers=A).json()
    r = client.post(URL, params={"mapping": "carrier_delta"}, content=SAMPLE.read_bytes(), headers=B)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["rows_ok"] == 0
    assert len(body["rejected"]) == 4
    assert {x["reason"] for x in body["rejected"]} == {"shipment id belongs to another tenant"}
    assert client.get("/shipments/SYNX-1001", headers=A).json() == before
    assert before["tenant_id"] == TENANT_A


def test_endpoint_same_tenant_reupload_still_replaces(client):
    for _ in range(2):
        r = client.post(URL, params={"mapping": "carrier_delta"}, content=SAMPLE.read_bytes(), headers=A)
        assert r.json()["rows_ok"] == 4
        assert r.json()["rejected"] == []


@pytest.mark.parametrize("bad", ["inf", "-inf", "nan"])
def test_non_finite_float_rejected(bad):
    row = _delta_row("SYNX-7001")
    row[5] = bad
    res = _load(_workbook([row, _delta_row("SYNX-7002")]))
    assert set(_by_id(res)) == {"SYNX-7002"}
    assert res["rejected"] == [{"row": 4, "field": "actual_weight_lb", "reason": "invalid value"}]


def test_footer_label_mid_data_is_flagged_not_dropped():
    mid = ["TOTAL"] + [None] * 12
    res = _load(_workbook([_delta_row("SYNX-8001"), mid, _delta_row("SYNX-8002")]))
    assert set(_by_id(res)) == {"SYNX-8001", "SYNX-8002"}
    reason = "footer label before end of data"
    assert res["rejected"] == [{"row": 5, "field": "shipment_id", "reason": reason}]
    assert res["footer"]["footer_total"] == Decimal("1289.50")


def _mapping():
    return json.loads((SAMPLE.parent.parent.parent / "mappings" / "carrier_delta.json").read_text())


def test_mapping_unknown_canonical_column_rejected():
    m = _mapping()
    m["columns"]["bogus_col"] = "Trk No"
    with pytest.raises(IngestError, match="unknown canonical column"):
        load_xlsx(m, b"", TENANT_A)


@pytest.mark.parametrize("key", ["base_charge", "tenant_id", "bogus_col"])
def test_mapping_constants_money_or_unknown_rejected(key):
    m = _mapping()
    m["constants"][key] = "1.00"
    with pytest.raises(IngestError, match="constants"):
        load_xlsx(m, b"", TENANT_A)


def test_mapping_missing_required_column_rejected():
    m = _mapping()
    del m["columns"]["zone"]
    with pytest.raises(IngestError, match="mapping missing required column: zone"):
        load_xlsx(m, b"", TENANT_A)


def _single(idx, value):
    row = _delta_row("SYNX-9001")
    row[idx] = value
    return _load(_workbook([row], footer=None))


@pytest.mark.parametrize("v", ["false", "0", "N", "no", False])
def test_residential_explicit_false_accepted(v):
    res = _single(4, v)
    assert res["rejected"] == []
    assert res["rows"][0]["is_residential"] is False


def test_residential_unrecognised_rejected():
    res = _single(4, "maybe")
    assert res["rows"] == []
    assert res["rejected"] == [{"row": 4, "field": "is_residential", "reason": "invalid value"}]


def test_zone_fractional_float_rejected():
    res = _single(3, 5.5)
    assert res["rows"] == []
    assert res["rejected"] == [{"row": 4, "field": "zone", "reason": "invalid value"}]


def test_zone_integral_float_accepted():
    assert _single(3, 5.0)["rows"][0]["zone"] == 5


def test_money_numeric_over_two_decimals_rejected():
    res = _single(9, 10.405)
    assert res["rows"] == []
    assert res["rejected"] == [{"row": 4, "field": "base_charge", "reason": "invalid money value"}]


def test_money_numeric_quantized_to_cents():
    r = _single(9, 10.4)["rows"][0]
    assert str(r["base_charge"]) == "10.40"


def test_cross_tenant_rejection_carries_row_number(client):
    client.post(URL, params={"mapping": "carrier_delta"}, content=SAMPLE.read_bytes(), headers=A)
    r = client.post(URL, params={"mapping": "carrier_delta"}, content=SAMPLE.read_bytes(), headers=B)
    assert [x["row"] for x in r.json()["rejected"]] == [4, 5, 6, 7]
