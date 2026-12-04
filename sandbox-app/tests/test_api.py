from decimal import Decimal

from app import queries
from app.db import build_connection, reset_conn
from tests.conftest import A, B


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_requires_api_key(client):
    assert client.get("/spend/by-carrier").status_code == 401
    assert client.get("/spend/by-carrier", headers={"x-api-key": "nope"}).status_code == 401


def test_spend_by_carrier_totals_match_month_totals(client):
    carriers = client.get("/spend/by-carrier", headers=A).json()
    months = client.get("/spend/by-month", headers=A).json()
    assert len(carriers) == 3
    assert sum(r["shipments"] for r in carriers) > 0
    assert sum(r["shipments"] for r in months) >= sum(r["shipments"] for r in carriers)


def _row(sid, tenant, ship_date, carrier, total):
    return {
        "shipment_id": sid,
        "tenant_id": tenant,
        "ship_date": ship_date,
        "carrier": carrier,
        "service": "Ground",
        "zone": 5,
        "is_residential": False,
        "actual_weight_lb": 1.0,
        "length_in": 1.0,
        "width_in": 1.0,
        "height_in": 1.0,
        "base_charge": total,
        "fuel_surcharge": 0,
        "residential_surcharge": 0,
        "das_surcharge": 0,
        "total_charge": total,
    }


def _load_boundary_rows():
    rows = [
        _row("a1", "tenant-demo-a", "2026-03-01", "X", "10.00"),
        _row("a2", "tenant-demo-a", "2026-03-31", "X", "7.50"),
        _row("a3", "tenant-demo-a", "2026-03-31", "Y", "12.25"),
        _row("a4", "tenant-demo-a", "2026-02-28", "X", "50.00"),
        _row("a5", "tenant-demo-a", "2026-04-01", "Y", "99.00"),
        _row("b1", "tenant-demo-b", "2026-03-15", "X", "1000.00"),
    ]
    reset_conn(build_connection(rows))


def test_by_carrier_full_month_matches_by_month_row(client):
    _load_boundary_rows()
    params = {"start_date": "2026-03-01", "end_date": "2026-03-31"}
    carriers = {r["carrier"]: r for r in client.get("/spend/by-carrier", params=params, headers=A).json()}
    assert set(carriers) == {"X", "Y"}
    assert carriers["X"]["shipments"] == 2
    assert Decimal(str(carriers["X"]["total_spend"])) == Decimal("17.50")
    assert carriers["Y"]["shipments"] == 1
    assert Decimal(str(carriers["Y"]["total_spend"])) == Decimal("12.25")

    months = {r["month"]: r for r in client.get("/spend/by-month", headers=A).json()}
    march = months["2026-03"]
    assert march["shipments"] == 3 == sum(r["shipments"] for r in carriers.values())
    assert Decimal(str(march["total_spend"])) == Decimal("29.75")
    assert sum(Decimal(str(r["total_spend"])) for r in carriers.values()) == Decimal("29.75")


def test_end_date_is_inclusive_for_single_day(client):
    _load_boundary_rows()
    params = {"start_date": "2026-03-31", "end_date": "2026-03-31"}
    rows = client.get("/spend/by-carrier", params=params, headers=A).json()
    assert sum(r["shipments"] for r in rows) == 2
    assert sum(Decimal(str(r["total_spend"])) for r in rows) == Decimal("19.75")


def test_by_carrier_excludes_other_tenants(client):
    _load_boundary_rows()
    params = {"start_date": "2026-03-01", "end_date": "2026-03-31"}
    rows = client.get("/spend/by-carrier", params=params, headers=B).json()
    assert len(rows) == 1
    assert rows[0]["carrier"] == "X"
    assert rows[0]["shipments"] == 1
    assert Decimal(str(rows[0]["total_spend"])) == Decimal("1000.00")


def test_by_carrier_sql_transpiles_to_bigquery():
    bq = queries.to_bigquery(queries.get("spend_by_carrier"))
    assert "ship_date <=" in bq


def _srow(sid, tenant, ship_date, carrier, base, fuel, resi, das):
    total = Decimal(base) + Decimal(fuel) + Decimal(resi) + Decimal(das)
    row = _row(sid, tenant, ship_date, carrier, str(total))
    row.update(
        base_charge=base,
        fuel_surcharge=fuel,
        residential_surcharge=resi,
        das_surcharge=das,
    )
    return row


def _load_surcharge_rows():
    rows = [
        _srow("s1", "tenant-demo-a", "2026-03-01", "X", "10.00", "1.55", "5.15", "0.00"),
        _srow("s2", "tenant-demo-a", "2026-03-31", "X", "20.00", "3.10", "0.00", "3.95"),
        _srow("s3", "tenant-demo-a", "2026-04-01", "X", "100.00", "10.00", "0.00", "0.00"),
        _srow("s4", "tenant-demo-b", "2026-03-15", "X", "1000.00", "0.00", "0.00", "0.00"),
    ]
    reset_conn(build_connection(rows))


MARCH = {"start_date": "2026-03-01", "end_date": "2026-03-31"}


def _surcharges(client, headers, params):
    r = client.get("/spend/surcharges", params=params, headers=headers)
    assert r.status_code == 200, r.text
    return {row["carrier"]: row for row in r.json()}


def _d(v):
    return Decimal(str(v))


def test_surcharge_parts_sum_to_carrier_total(client):
    _load_surcharge_rows()
    x = _surcharges(client, A, MARCH)["X"]
    assert _d(x["base"]) == Decimal("30.00")
    assert _d(x["fuel"]) == Decimal("4.65")
    assert _d(x["residential"]) == Decimal("5.15")
    assert _d(x["das"]) == Decimal("3.95")
    assert _d(x["total"]) == Decimal("43.75")
    assert _d(x["base"]) + _d(x["fuel"]) + _d(x["residential"]) + _d(x["das"]) == _d(x["total"])
    by_carrier = {r["carrier"]: r for r in client.get("/spend/by-carrier", params=MARCH, headers=A).json()}
    assert _d(by_carrier["X"]["total_spend"]) == _d(x["total"])


def test_surcharge_share_is_pct_of_total(client):
    _load_surcharge_rows()
    # (4.65 + 5.15 + 3.95) / 43.75 = 13.75 / 43.75 = 31.43% -> 31.4
    x = _surcharges(client, A, MARCH)["X"]
    assert _d(x["surcharge_share_pct"]) == Decimal("31.4")


def test_surcharges_end_date_inclusive(client):
    _load_surcharge_rows()
    params = {"start_date": "2026-03-31", "end_date": "2026-03-31"}
    x = _surcharges(client, A, params)["X"]
    assert _d(x["base"]) == Decimal("20.00")
    assert _d(x["total"]) == Decimal("27.05")
    # 7.05 / 27.05 = 26.06% -> 26.1
    assert _d(x["surcharge_share_pct"]) == Decimal("26.1")


def test_surcharges_exclude_other_tenants(client):
    _load_surcharge_rows()
    got = _surcharges(client, B, MARCH)
    assert set(got) == {"X"}
    assert _d(got["X"]["total"]) == Decimal("1000.00")
    assert _d(got["X"]["surcharge_share_pct"]) == Decimal("0.0")


def test_surcharge_share_is_zero_without_surcharges(client):
    _load_surcharge_rows()
    x = _surcharges(client, B, MARCH)["X"]
    assert x["surcharge_share_pct"] is not None
    assert float(x["surcharge_share_pct"]) == 0.0


def test_surcharges_sql_transpiles_to_bigquery():
    bq = queries.to_bigquery(queries.get("spend_surcharges"))
    assert "ship_date <=" in bq


def test_list_shipments_is_tenant_scoped(client):
    rows = client.get("/shipments?limit=500", headers=A).json()
    assert rows and {r["tenant_id"] for r in rows} == {"tenant-demo-a"}


def _load_many(n, tenant="tenant-demo-a"):
    from datetime import date, timedelta

    start = date(2025, 1, 1)
    rows = [_row(f"M{i:04d}", tenant, str(start + timedelta(days=i)), "X", "1.00") for i in range(n)]
    reset_conn(build_connection(rows))


def test_shipments_limit_is_capped_at_500(client):
    _load_many(501)
    assert len(client.get("/shipments?limit=9999", headers=A).json()) == 500


def test_shipments_limit_floor_is_one(client):
    _load_many(501)
    assert len(client.get("/shipments?limit=0", headers=A).json()) == 1


def test_shipments_ordered_by_ship_date_desc(client):
    _load_many(501)
    rows = client.get("/shipments?limit=3", headers=A).json()
    # day offsets 500, 499, 498 from 2025-01-01
    assert [r["shipment_id"] for r in rows] == ["M0500", "M0499", "M0498"]
    assert [r["ship_date"] for r in rows] == ["2026-05-16", "2026-05-15", "2026-05-14"]


def test_explain_uses_only_computed_numbers(client):
    body = client.get("/spend/explain", headers=B).json()
    assert body["verified"] is True
    assert body["provider"] == "fake"
    assert body["facts"]["total_spend"] in body["text"]


def test_ingest_csv_round_trip(client):
    csv_text = (
        "shipment_id,ship_date,carrier,service,zone,is_residential,actual_weight_lb,"
        "length_in,width_in,height_in,base_charge,fuel_surcharge,residential_surcharge,das_surcharge\n"
        "NEW-1,2026-11-02,Synthetic Carrier Alpha,Ground,5,true,3.2,12,10,8,10.00,1.55,5.15,0\n"
    )
    r = client.post("/ingest/csv", content=csv_text, headers=A)
    assert r.status_code == 200, r.text
    assert r.json()["inserted"] == 1
    got = client.get("/shipments/NEW-1", headers=A).json()
    assert Decimal(str(got["total_charge"])) == Decimal("16.70")


def test_ingest_rejects_missing_columns(client):
    r = client.post("/ingest/csv", content="shipment_id,ship_date\nX,2026-01-01\n", headers=A)
    assert r.status_code == 422


def _drow(sid, tenant, actual, dims, total, date="2026-03-10"):
    row = _row(sid, tenant, date, "X", total)
    row.update(actual_weight_lb=actual, length_in=dims[0], width_in=dims[1], height_in=dims[2])
    return row


def _load_dim_rows():
    rows = [
        _drow("A1", "tenant-demo-a", 2.0, (12, 12, 13), "40.00"),
        _drow("A2", "tenant-demo-a", 20.0, (10, 10, 10), "25.00"),
        _drow("A3", "tenant-demo-a", 3.0, (12, 12, 12), "30.00"),
        _drow("A4", "tenant-demo-a", 5.0, (6, 6, 6), "9.00"),
        _drow("A5", "tenant-demo-a", 7.0, (7, 139, 1), "12.00"),
        _drow("B1", "tenant-demo-b", 1.0, (12, 12, 13), "500.00"),
    ]
    reset_conn(build_connection(rows))


def _dim(client, headers, params=MARCH):
    r = client.get("/reports/dim-weight", params=params, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_dim_report_counts_only_dim_billed_rows(client):
    _load_dim_rows()
    body = _dim(client, A)
    assert body["count"] == 2
    assert body["share_pct"] == "40.0"  # 2 of 5 March rows


def test_dim_report_spend_sums(client):
    _load_dim_rows()
    assert _dim(client, A)["spend"] == "70.00"  # 40.00 + 30.00


def test_dim_report_tie_not_counted_or_in_top(client):
    _load_dim_rows()
    body = _dim(client, A)
    assert "A5" not in [t["shipment_id"] for t in body["top"]]
    assert body["count"] == 2


def test_dim_report_top_sorted_by_excess(client):
    _load_dim_rows()
    top = _dim(client, A)["top"]
    assert [(t["shipment_id"], t["excess_lb"]) for t in top] == [("A1", 12), ("A3", 10)]


def test_dim_report_top_capped_at_ten(client):
    # dim = e+1, actual 1 -> excess e, for e = 1..12
    rows = [_drow(f"C{e}", "tenant-demo-a", 1.0, (1, 1, 139 * (e + 1)), "1.00") for e in range(1, 13)]
    reset_conn(build_connection(rows))
    body = _dim(client, A)
    assert body["count"] == 12
    assert [t["excess_lb"] for t in body["top"]] == list(range(12, 2, -1))


def test_dim_report_tenant_scoped(client):
    _load_dim_rows()
    body = _dim(client, B)
    assert body["count"] == 1
    assert body["spend"] == "500.00"
    assert body["share_pct"] == "100.0"
    assert _dim(client, A)["count"] == 2


def test_dim_report_empty_range(client):
    _load_dim_rows()
    body = _dim(client, B, {"start_date": "2025-01-01", "end_date": "2025-12-31"})
    assert body["count"] == 0
    assert body["share_pct"] == "0.0"
    assert body["top"] == []


def test_dim_report_share_pct_rounds_half_away_from_zero(client):
    # 1 dim-billed of 16 rows = 6.25% -> "6.3" (half away from zero), not "6.2"
    rows = [_drow("D0", "tenant-demo-a", 2.0, (12, 12, 13), "40.00")]
    rows += [_drow(f"D{i}", "tenant-demo-a", 20.0, (10, 10, 10), "25.00") for i in range(1, 16)]
    reset_conn(build_connection(rows))
    body = _dim(client, A)
    assert body["count"] == 1
    assert body["share_pct"] == "6.3"
