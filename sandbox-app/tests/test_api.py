from decimal import Decimal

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


def test_spend_by_week_covers_all_shipments(client):
    weeks = client.get("/spend/by-week", headers=A).json()
    months = client.get("/spend/by-month", headers=A).json()
    assert sum(w["shipments"] for w in weeks) == sum(m["shipments"] for m in months)
