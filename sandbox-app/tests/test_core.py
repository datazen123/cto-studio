import pytest

from app import queries
from app.explain import explain, verify
from app.llm import FakeProvider
from app.rating import billable_weight_lb, dim_weight_lb


@pytest.mark.parametrize("name", sorted(queries.QUERIES))
def test_every_query_transpiles_to_bigquery(name):
    bq = queries.to_bigquery(queries.get(name))
    assert "shipments" in bq
    assert "$" not in bq  # named params must become @params


def test_dim_weight_example():
    assert dim_weight_lb(12, 12, 12) >= 12


def test_billable_weight_uses_larger_value():
    assert billable_weight_lb(30.0, 6, 6, 6) == 30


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
