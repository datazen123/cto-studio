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


def test_list_shipments_is_tenant_scoped(client):
    rows = client.get("/shipments?limit=500", headers=A).json()
    assert rows and {r["tenant_id"] for r in rows} == {"tenant-demo-a"}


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
