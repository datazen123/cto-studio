import csv
import io
from decimal import Decimal

from app.csv_export import rows_to_csv
from app.db import build_connection, reset_conn
from tests.conftest import A, B
from tests.test_api import _load_boundary_rows, _row

MARCH = {"start_date": "2026-03-01", "end_date": "2026-03-31"}
URL = "/spend/by-carrier.csv"
HEADER = ["carrier", "shipments", "total_spend", "avg_cost"]


def _csv(client, headers=A, params=MARCH):
    r = client.get(URL, params=params, headers=headers)
    assert r.status_code == 200, r.text
    return r


def _table(client, headers=A, params=MARCH):
    text = _csv(client, headers, params).text
    return list(csv.reader(io.StringIO(text, newline="")))


def _by_carrier(client, headers=A, params=MARCH):
    return {r[0]: r[1:] for r in _table(client, headers, params)[1:]}


def _load_carriers(*names, total="5.00"):
    rows = [_row(f"e{i}", "tenant-demo-a", "2026-03-10", n, total) for i, n in enumerate(names)]
    reset_conn(build_connection(rows))


def test_csv_header_row(client):
    _load_boundary_rows()
    assert _table(client)[0] == HEADER
    assert _csv(client).text.splitlines()[0] == "carrier,shipments,total_spend,avg_cost"


def test_csv_rows_equal_json_rows(client):
    _load_boundary_rows()
    got = _by_carrier(client)
    assert got == {"X": ["2", "17.50", "8.75"], "Y": ["1", "12.25", "12.25"]}
    json_rows = client.get("/spend/by-carrier", params=MARCH, headers=A).json()
    assert len(json_rows) == len(got) == 2
    for jr in json_rows:
        c = got[jr["carrier"]]
        assert int(c[0]) == jr["shipments"]
        assert Decimal(c[1]) == Decimal(str(jr["total_spend"]))
        assert Decimal(c[2]) == Decimal(str(jr["avg_cost"]))


def test_csv_same_filters_as_json(client):
    _load_boundary_rows()
    params = {"start_date": "2026-03-31", "end_date": "2026-03-31"}
    assert _by_carrier(client, A, params) == {
        "X": ["1", "7.50", "7.50"],
        "Y": ["1", "12.25", "12.25"],
    }


def test_csv_content_disposition_attachment(client):
    _load_boundary_rows()
    r = _csv(client)
    assert r.headers["content-disposition"] == 'attachment; filename="spend-by-carrier.csv"'
    assert r.headers["content-type"].startswith("text/csv")


def test_csv_requires_api_key(client):
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers={"x-api-key": "nope"}).status_code == 401


def test_csv_tenant_scoped(client):
    _load_boundary_rows()
    assert _by_carrier(client, B) == {"X": ["1", "1000.00", "1000.00"]}


def test_csv_empty_range_is_header_only(client):
    _load_boundary_rows()
    params = {"start_date": "2025-01-01", "end_date": "2025-12-31"}
    assert _table(client, B, params) == [HEADER]


def test_csv_escapes_formula_prefixes(client):
    _load_carriers("=2+3", "+Ops", "-Ops", "@Ops")
    got = _by_carrier(client)
    assert set(got) == {"'=2+3", "'+Ops", "'-Ops", "'@Ops"}
    for cells in got.values():
        assert cells == ["1", "5.00", "5.00"]


def test_csv_dangerous_carrier_differs_from_json_by_one_apostrophe(client):
    _load_carriers("=2+3")
    json_carriers = [r["carrier"] for r in client.get("/spend/by-carrier", params=MARCH, headers=A).json()]
    assert json_carriers == ["=2+3"]
    csv_carriers = list(_by_carrier(client))
    assert csv_carriers == ["'=2+3"]
    assert csv_carriers[0].removeprefix("'") == json_carriers[0]


def test_rows_to_csv_negative_zero_is_normalised():
    row = {"carrier": "X", "shipments": 1, "total_spend": Decimal("-0.004"), "avg_cost": -0.004}
    out = list(csv.reader(io.StringIO(rows_to_csv([row]), newline="")))
    assert out[1] == ["X", "1", "0.00", "0.00"]


def test_csv_escapes_tab_and_cr_prefixes(client):
    _load_carriers("\tOps", "\rOps")
    got = _by_carrier(client)
    assert set(got) == {"'\tOps", "'\rOps"}


def test_csv_keeps_negative_amounts_unescaped(client):
    _load_carriers("Credit", total="-4.00")
    assert _by_carrier(client) == {"Credit": ["1", "-4.00", "-4.00"]}
