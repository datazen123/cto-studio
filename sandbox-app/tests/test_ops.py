"""Issue #12: request logs and /ops/metrics.

Interface these tests expect from the (not yet written) `app.ops` module:
  ops.reset()              clear counters, latency samples
  ops.record_latency(ms)   append one latency sample (deque maxlen=1000)
  ops.p95(samples)         nearest-rank p95 of a list of numbers
Log lines go to the stdlib logger named "app.request", one JSON object per request,
with keys exactly {event, request_id, route, status, ms, tenant, llm_calls, llm_ms}.
The logger must propagate to root so caplog sees it.
GET /ops/metrics is open (no API key) and is not counted in its own snapshot.
"""

import csv
import io
import json
import logging
import re
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from app import queries
from app.main import app
from tests.conftest import A

LOGGER = "app.request"
LOG_KEYS = {"event", "request_id", "route", "status", "ms", "tenant", "llm_calls", "llm_ms"}


@pytest.fixture
def ops():
    from app import ops as ops_mod

    ops_mod.reset()
    yield ops_mod
    ops_mod.reset()


@pytest.fixture
def quiet_client():
    """Like `client`, but a crashing handler gives a 500 response instead of raising."""
    return TestClient(app, raise_server_exceptions=False)


def _metrics(c):
    r = c.get("/ops/metrics")
    assert r.status_code == 200, r.text
    return r.json()


def _lines(caplog):
    return [json.loads(rec.getMessage()) for rec in caplog.records if rec.name == LOGGER]


# ---- counters ---------------------------------------------------------------


def test_metrics_counts_requests_by_status_class(ops, client):
    assert client.get("/health").status_code == 200
    assert client.get("/shipments").status_code == 401
    assert client.get("/shipments/SHP-X", headers=A).status_code == 404
    m = _metrics(client)
    assert set(m) == {"requests", "4xx", "5xx", "llm_calls", "llm_failures", "p95_ms"}
    assert (m["requests"], m["4xx"], m["5xx"]) == (3, 2, 0)
    assert (m["llm_calls"], m["llm_failures"]) == (0, 0)
    # The metrics call itself is not in the snapshot it returns, but is counted afterwards.
    assert _metrics(client)["requests"] == 4


def test_metrics_counts_5xx_when_handler_raises(ops, quiet_client, monkeypatch):
    def boom(name):
        raise RuntimeError("query registry exploded")

    monkeypatch.setattr(queries, "get", boom)
    assert quiet_client.get("/spend/by-carrier", headers=A).status_code == 500
    m = _metrics(quiet_client)
    assert (m["requests"], m["4xx"], m["5xx"]) == (1, 0, 1)


# ---- p95 --------------------------------------------------------------------


def test_p95_is_nearest_rank(ops):
    # 1..20: rank = ceil(0.95 * 20) = 19 -> 19
    assert ops.p95(list(range(1, 21))) == 19
    # 10 samples: rank = ceil(9.5) = 10 -> the max
    assert ops.p95([10, 20, 30, 40, 50, 60, 70, 80, 90, 100]) == 100
    # unsorted input, single sample
    assert ops.p95([5]) == 5
    assert ops.p95([3, 1, 2, 20, 19] + list(range(4, 19))) == 19


def test_p95_uses_last_1000_samples(ops, client):
    for _ in range(1000):
        ops.record_latency(1000)
    for _ in range(1000):
        ops.record_latency(1)
    # all 1000-ms samples have been pushed out of the window
    assert _metrics(client)["p95_ms"] == 1


# ---- LLM accounting ---------------------------------------------------------


def test_llm_success_counts_one_call(ops, client):
    assert client.get("/spend/explain", headers=A).status_code == 200
    m = _metrics(client)
    assert (m["llm_calls"], m["llm_failures"], m["5xx"]) == (1, 0, 0)


def test_llm_failure_counted_and_500(ops, quiet_client, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-TEST-SECRET")

    def down(*a, **k):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "post", down)
    r = quiet_client.get("/budget/explain", params={"month": "2026-03", "budget": "100"}, headers=A)
    assert r.status_code == 500
    m = _metrics(quiet_client)
    assert (m["llm_calls"], m["llm_failures"], m["5xx"]) == (1, 1, 1)


# ---- log line ---------------------------------------------------------------


def test_request_log_line_shape(ops, client, caplog):
    caplog.set_level(logging.INFO)
    client.get("/health")
    client.get("/spend/explain", headers=A)
    health, explain = _lines(caplog)

    assert set(health) == LOG_KEYS
    assert health["event"] == "request"
    assert health["route"] == "/health"
    assert health["status"] == 200
    assert health["tenant"] is None
    assert (health["llm_calls"], health["llm_ms"]) == (0, 0)
    assert isinstance(health["ms"], int | float) and health["ms"] >= 0
    assert isinstance(health["request_id"], str) and health["request_id"]

    assert set(explain) == LOG_KEYS
    assert explain["tenant"] == "tenant-demo-a"
    assert explain["llm_calls"] == 1
    assert isinstance(explain["llm_ms"], int | float) and 0 <= explain["llm_ms"] <= explain["ms"]


def test_log_route_is_template_not_path(ops, client, caplog):
    caplog.set_level(logging.INFO)
    client.get("/shipments/SHP-SECRET-42", headers=A)
    (line,) = _lines(caplog)
    assert line["route"] == "/shipments/{shipment_id}"
    assert line["status"] == 404
    assert "SHP-SECRET-42" not in json.dumps(line)


def test_request_id_header_kept_only_if_safe(ops, client, caplog):
    caplog.set_level(logging.INFO)
    ok = "abc-123-DEF"
    edge = "a" * 64
    too_long = "a" * 65
    bad = "has space;and/punct"
    sent = [ok, edge, too_long, bad, None]
    for rid in sent:
        r = client.get("/health", headers={"x-request-id": rid} if rid else {})
        assert r.headers["x-request-id"]
    lines = _lines(caplog)
    ids = [ln["request_id"] for ln in lines]
    assert ids[0] == ok
    assert ids[1] == edge
    for got in ids[2:]:
        assert uuid.UUID(got).version == 4
    assert len(set(ids[2:])) == 3
    # the response header carries the same id that was logged
    r = client.get("/health", headers={"x-request-id": ok})
    assert r.headers["x-request-id"] == ok
    assert re.fullmatch(r"[A-Za-z0-9-]{1,64}", r.headers["x-request-id"])


# ---- nothing sensitive in logs ----------------------------------------------


@pytest.mark.parametrize("llm_fails", [False, True])
def test_logs_contain_no_api_key(ops, quiet_client, monkeypatch, caplog, llm_fails):
    secret = "sk-ant-TEST-SECRET"  # studio-allow-secret
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.setenv("ANTHROPIC_API_KEY", secret)

    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"content": [{"text": "Total spend was $0."}]}

    def post(*a, **k):
        if llm_fails:
            raise httpx.ConnectError(f"cannot reach host with key {secret}")
        return Resp()

    monkeypatch.setattr(httpx, "post", post)
    caplog.set_level(logging.DEBUG)
    quiet_client.get("/spend/explain", headers=A)
    quiet_client.get("/shipments", headers={"x-api-key": "wrong-key-zzz"})
    assert any(ln["route"] == "/spend/explain" for ln in _lines(caplog))
    text = caplog.text
    for rec in caplog.records:
        text += repr(rec.__dict__)
    for forbidden in ("demo-key-a", secret, "wrong-key-zzz"):
        assert forbidden not in text


HEADER = [
    "shipment_id", "ship_date", "carrier", "service", "zone", "is_residential",
    "actual_weight_lb", "length_in", "width_in", "height_in",
    "base_charge", "fuel_surcharge", "residential_surcharge", "das_surcharge",
]  # fmt: skip


def _csv(*rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(HEADER)
    w.writerows(rows)
    return buf.getvalue()


def _row(sid, base):
    return [sid, "2026-11-02", "Synthetic Carrier Alpha", "Ground", "5", "true", "3.2", "12", "10", "8",
            base, "1.55", "5.15", "0"]  # fmt: skip


def test_logs_contain_no_row_data(ops, client, caplog):
    caplog.set_level(logging.DEBUG)
    ok = client.post("/ingest/csv", content=_csv(_row("SHP-LEAK-0001", "123.45")), headers=A)
    assert ok.status_code == 200, ok.text
    bad = client.post("/ingest/csv", content=_csv(_row("SHP-LEAK-0002", "123.45x")), headers=A)
    assert bad.status_code == 422, bad.text
    lines = [ln for ln in _lines(caplog) if ln["route"] == "/ingest/csv"]
    assert [ln["status"] for ln in lines] == [200, 422]
    text = caplog.text
    for rec in caplog.records:
        text += repr(rec.__dict__)
    for forbidden in ("SHP-LEAK", "123.45", "Synthetic Carrier Alpha"):
        assert forbidden not in text
