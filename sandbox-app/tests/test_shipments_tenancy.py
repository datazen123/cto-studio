"""Issue #11: shipment reads and ingest must respect tenant boundaries."""

import csv
import io
from decimal import Decimal

from tests.conftest import A, B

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


def _seed_a_1001(client):
    # 10.00 + 1.50 + 0.84 + 0.00 = 12.34, owned by tenant-demo-a
    r = client.post("/ingest/csv", content=_csv(_row("A-1001", "10.00", "1.50", "0.84", "0.00")), headers=A)
    assert r.status_code == 200, r.text


def test_get_shipment_other_tenant_returns_404(client):
    _seed_a_1001(client)
    r = client.get("/shipments/A-1001", headers=B)
    assert r.status_code == 404, r.text
    assert r.json() == {"detail": "not found"}


def test_get_shipment_unknown_id_returns_same_404(client):
    _seed_a_1001(client)
    r = client.get("/shipments/NOPE-1", headers=B)
    assert r.status_code == 404, r.text
    assert r.json() == {"detail": "not found"}


def test_get_shipment_own_tenant_returns_row(client):
    _seed_a_1001(client)
    r = client.get("/shipments/A-1001", headers=A)
    assert r.status_code == 200, r.text
    body = r.json()
    assert Decimal(str(body["total_charge"])) == Decimal("12.34")
    assert body["tenant_id"] == "tenant-demo-a"


def test_csv_ingest_refuses_shipment_id_owned_by_other_tenant(client):
    _seed_a_1001(client)
    r = client.post("/ingest/csv", content=_csv(_row("A-1001", "99.00", "0", "0", "0")), headers=B)
    assert r.status_code == 422, r.text
    got = client.get("/shipments/A-1001", headers=A)
    assert got.status_code == 200, got.text
    assert Decimal(str(got.json()["total_charge"])) == Decimal("12.34")
    assert got.json()["tenant_id"] == "tenant-demo-a"


def test_csv_ingest_allows_own_reupload_and_fresh_id_for_other_tenant(client):
    _seed_a_1001(client)
    again = client.post("/ingest/csv", content=_csv(_row("A-1001", "11.00", "0", "0", "0")), headers=A)
    assert again.status_code == 200, again.text
    fresh = client.post("/ingest/csv", content=_csv(_row("B-2001", "5.00", "0", "0", "0")), headers=B)
    assert fresh.status_code == 200, fresh.text


def test_csv_ingest_rejects_oversized_body(client):
    r = client.post("/ingest/csv", content=b"x" * (5 * 1024 * 1024 + 1), headers=A)
    assert r.status_code == 413, r.text


def test_read_routes_never_return_other_tenant_ids(client):
    _seed_a_1001(client)
    for path in ("/shipments", "/spend/by-month", "/reports/dim-weight", "/spend/surcharges"):
        r = client.get(path, headers=B)
        assert r.status_code == 200, f"{path}: {r.text}"
        assert "A-1001" not in r.text, path
