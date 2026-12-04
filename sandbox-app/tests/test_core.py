import pytest

from app import queries, rating
from app.explain import explain, verify
from app.llm import FakeProvider
from app.rating import billable_weight_lb, dim_weight_lb


@pytest.mark.parametrize("name", sorted(queries.QUERIES))
def test_every_query_transpiles_to_bigquery(name):
    bq = queries.to_bigquery(queries.get(name))
    assert "shipments" in bq
    assert "$" not in bq  # named params must become @params


def test_dim_weight_rounds_up_example():
    # 12*12*13 = 1872; 1872/139 = 13.47 -> 14
    assert dim_weight_lb(12, 12, 13) == 14


def test_dim_weight_exact_multiple_is_not_bumped():
    # 1*1*139 = 139; 139/139 = 1.0 exactly -> 1
    assert dim_weight_lb(1, 1, 139) == 1


def test_dim_weight_exact_multiple_two():
    # 2*139*1 = 278; 278/139 = 2.0 exactly -> 2
    assert dim_weight_lb(2, 139, 1) == 2


def test_dim_weight_rounds_up_just_above_half():
    # 12*12*12 = 1728; 1728/139 = 12.43 -> 13
    assert dim_weight_lb(12, 12, 12) == 13


def test_dim_weight_float_dims_no_noise():
    # 10.0*10.0*13.9 = 1390 (to float noise); 1390/139 = 10 -> 10, not 11
    assert dim_weight_lb(10.0, 10.0, 13.9) == 10


def test_billable_takes_rounded_up_dim():
    # actual 1.2 -> 2; dim 1872/139 = 13.47 -> 14
    assert billable_weight_lb(1.2, 12, 12, 13) == 14


def test_billable_weight_uses_larger_value():
    assert billable_weight_lb(30.0, 6, 6, 6) == 30


def test_actual_billable_rounds_up():
    assert rating.actual_billable_lb(1.2) == 2
    assert rating.actual_billable_lb(7.0) == 7


def test_dim_excess_rounds_actual_up():
    # dim 12*12*13/139 -> 14; actual 1.2 -> 2; excess 12
    assert rating.dim_excess_lb(1.2, 12, 12, 13) == 12


def test_dim_excess_tie_is_zero():
    # dim 7*139*1/139 = 7 exactly; actual 7.0 -> 7; tie
    assert rating.dim_excess_lb(7.0, 7, 139, 1) == 0


def test_dim_excess_zero_when_actual_wins():
    # dim 1000/139 -> 8; actual 20 -> 20; never negative
    assert rating.dim_excess_lb(20.0, 10, 10, 10) == 0


def test_verify_flags_invented_numbers():
    facts = {"total_spend": "1234.50", "top_carrier_share_pct": "41.2"}
    assert verify("Spend was $1,234.50 and 41.2% went to one carrier.", facts) == []
    assert verify("Spend was $1,234.50, up 18% on last year.", facts) == ["18"]


class LyingProvider:
    name = "liar"

    def explain(self, facts):
        return "Spend rose 37% this quarter."


def test_explain_falls_back_when_model_invents_numbers():
    facts = {"total_spend": "100.00", "top_carrier": "X", "top_carrier_share_pct": "50.0"}
    out = explain(facts, LyingProvider())
    assert out["verified"] is False
    assert out["rejected_numbers"] == ["37"]
    assert out["text"] == FakeProvider().explain(facts)


def test_main_has_no_inline_sql():
    import re
    from pathlib import Path

    src = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text()
    pattern = r"(?i)\b(select|insert|update|delete|create table|copy)\b"
    assert re.findall(pattern, src) == []


def test_registry_has_list_and_insert_entries():
    assert {"list_shipments", "shipment_insert"} <= set(queries.QUERIES)


def test_shipment_columns_match_schema():
    import re

    from app import db

    body = db.SCHEMA.split("(", 1)[1].rsplit(")", 1)[0]
    names = tuple(re.match(r"\s*(\w+)", line).group(1) for line in body.strip().splitlines())
    assert len(names) == 16
    assert len(queries.SHIPMENT_COLUMNS) == 16
    assert tuple(queries.SHIPMENT_COLUMNS) == names


def test_list_shipments_bigquery_keeps_tenant_filter():
    bq = queries.to_bigquery(queries.get("list_shipments"))
    assert "tenant_id = @tenant_id" in bq
