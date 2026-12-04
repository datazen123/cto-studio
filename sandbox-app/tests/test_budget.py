"""Budget tracker (issue #8): month-end run-rate projection vs a budget. All values hand-computed."""

from app.db import build_connection, reset_conn
from app.explain import verify
from tests.conftest import A, B

TENANT_A = "tenant-demo-a"
TENANT_B = "tenant-demo-b"


def _row(sid, tenant, ship_date, total):
    return {
        "shipment_id": sid,
        "tenant_id": tenant,
        "ship_date": ship_date,
        "carrier": "X",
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


def _load(*specs):
    """specs: (shipment_id, tenant, ship_date, total)"""
    reset_conn(build_connection([_row(*s) for s in specs]))


def _budget(client, month, budget, as_of=None, headers=A):
    params = {"month": month, "budget": budget}
    if as_of:
        params["as_of"] = as_of
    r = client.get("/budget", params=params, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_run_rate_projects_linear_month_end(client):
    # spend 9000.00 over 10 of 30 days -> 9000 * 30 / 10 = 27000.00; 36.0% of 25000; over by 2000.00
    _load(("n1", TENANT_A, "2026-11-01", "4000.00"), ("n2", TENANT_A, "2026-11-10", "5000.00"))
    body = _budget(client, "2026-11", 25000, "2026-11-10")
    assert body["month"] == "2026-11"
    assert body["budget"] == "25000.00"
    assert body["spend_to_date"] == "9000.00"
    assert body["days_elapsed"] == 10
    assert body["days_in_month"] == 30
    assert body["percent_used"] == "36.0"
    assert body["projected_month_end"] == "27000.00"
    assert body["projected_over_by"] == "2000.00"
    assert body["direction"] == "over"


def test_run_rate_rounds_half_up_to_cents(client):
    # 10000.00 * 30 / 7 = 42857.142857... -> 42857.14
    _load(("r1", TENANT_A, "2026-11-07", "10000.00"))
    body = _budget(client, "2026-11", 25000, "2026-11-07")
    assert body["days_elapsed"] == 7
    assert body["projected_month_end"] == "42857.14"


def test_percent_used_one_decimal(client):
    # 8333.33 / 25000 = 33.33332% -> 33.3
    _load(("p1", TENANT_A, "2026-11-10", "8333.33"))
    body = _budget(client, "2026-11", 25000, "2026-11-10")
    assert body["spend_to_date"] == "8333.33"
    assert body["percent_used"] == "33.3"


def test_under_budget_reports_gap(client):
    # 4000.00 * 30 / 10 = 12000.00; gap to 25000 is 13000.00 under
    _load(("u1", TENANT_A, "2026-11-10", "4000.00"))
    body = _budget(client, "2026-11", 25000, "2026-11-10")
    assert body["projected_month_end"] == "12000.00"
    assert body["projected_over_by"] == "13000.00"
    assert body["direction"] == "under"


def test_full_past_month_projects_actual_spend(client):
    # as_of is the last day of Nov (30 of 30 days); independent of today's date.
    _load(("f1", TENANT_A, "2026-11-03", "6000.00"), ("f2", TENANT_A, "2026-11-30", "15000.00"))
    body = _budget(client, "2026-11", 25000, "2026-11-30")
    assert body["days_elapsed"] == 30
    assert body["spend_to_date"] == "21000.00"
    assert body["projected_month_end"] == "21000.00"
    assert body["projected_over_by"] == "4000.00"
    assert body["direction"] == "under"


def test_run_rate_tie_rounds_half_up(client):
    # 0.05 * 30 / 12 = 0.125 exactly -> half-up 0.13 (half-even would give 0.12)
    _load(("h1", TENANT_A, "2026-11-12", "0.05"))
    body = _budget(client, "2026-11", 25000, "2026-11-12")
    assert body["days_elapsed"] == 12
    assert body["projected_month_end"] == "0.13"


def test_budget_rejects_year_zero_month(client):
    params = {"month": "0000-01", "budget": 100, "as_of": "2026-11-10"}
    r = client.get("/budget", params=params, headers=A)
    assert r.status_code == 422, r.status_code


def test_budget_rejects_as_of_before_month_start(client):
    _load(("b1", TENANT_A, "2026-11-10", "100.00"))
    params = {"month": "2026-12", "budget": 100, "as_of": "2026-11-30"}
    for path in ("/budget", "/budget/explain"):
        r = client.get(path, params=params, headers=A)
        assert r.status_code == 422, (path, r.status_code, r.text)


def test_projection_excludes_shipments_after_as_of(client):
    _load(("x1", TENANT_A, "2026-11-10", "9000.00"), ("x2", TENANT_A, "2026-11-11", "5000.00"))
    body = _budget(client, "2026-11", 25000, "2026-11-10")
    assert body["spend_to_date"] == "9000.00"
    assert body["projected_month_end"] == "27000.00"


def test_days_in_month_handles_leap_year(client):
    _load(("l1", TENANT_A, "2028-02-10", "100.00"))
    body = _budget(client, "2028-02", 1000, "2028-02-29")
    assert body["days_in_month"] == 29
    assert body["days_elapsed"] == 29


def test_budget_is_tenant_scoped(client):
    # B's 1000.00 on day 5 of 30 -> 1000 * 30 / 5 = 6000.00; A's 99999.00 must not leak in.
    _load(("t1", TENANT_B, "2026-11-05", "1000.00"), ("t2", TENANT_A, "2026-11-05", "99999.00"))
    body = _budget(client, "2026-11", 25000, "2026-11-05", headers=B)
    assert body["spend_to_date"] == "1000.00"
    assert body["projected_month_end"] == "6000.00"


def test_budget_rejects_bad_month_or_budget(client):
    ok = {"month": "2026-11", "budget": 25000, "as_of": "2026-11-10"}
    assert client.get("/budget", params=ok, headers=A).status_code == 200
    for bad in ({"month": "2026-13"}, {"budget": 0}, {"budget": -5}):
        r = client.get("/budget", params={**ok, **bad}, headers=A)
        assert r.status_code == 422, (bad, r.status_code)


def test_budget_requires_api_key(client):
    params = {"month": "2026-11", "budget": 25000, "as_of": "2026-11-10"}
    assert client.get("/budget", params=params).status_code == 401
    assert client.get("/budget", params=params, headers={"x-api-key": "nope"}).status_code == 401


def _explain(client):
    params = {"month": "2026-11", "budget": 25000, "as_of": "2026-11-10"}
    r = client.get("/budget/explain", params=params, headers=A)
    assert r.status_code == 200, r.text
    return r.json()


def test_budget_explain_is_verified_with_fake_provider(client):
    _load(("e1", TENANT_A, "2026-11-01", "4000.00"), ("e2", TENANT_A, "2026-11-10", "5000.00"))
    body = _explain(client)
    assert body["verified"] is True
    assert body["rejected_numbers"] == []
    assert "27000.00" in body["text"]
    assert "36.0" in body["text"]


class LyingProvider:
    name = "liar"

    def explain(self, facts):
        # 30001.00 is not any computed fact (projected is 27000.00).
        return "You will end the month at 30001.00."


def test_budget_explain_falls_back_when_model_invents_numbers(client, monkeypatch):
    _load(("g1", TENANT_A, "2026-11-01", "4000.00"), ("g2", TENANT_A, "2026-11-10", "5000.00"))
    monkeypatch.setattr("app.main.get_provider", lambda: LyingProvider())
    body = _explain(client)
    assert body["verified"] is False
    assert "30001" in body["rejected_numbers"]
    assert "None" not in body["text"]


def test_verify_accepts_absolute_overage_wording():
    facts = {
        "month": "2026-11",
        "budget": "25000.00",
        "projected_month_end": "27000.00",
        "projected_over_by": "2000.00",
        "direction": "over",
    }
    assert verify("over budget by $2,000.00", facts) == []
