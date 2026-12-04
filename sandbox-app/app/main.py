"""Parcel Spend API (SYNTHETIC test product)."""

import calendar
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from app import budget as budget_mod
from app import ops, queries
from app.auth import current_tenant
from app.csv_export import rows_to_csv
from app.db import get_conn
from app.explain import explain
from app.ingest import IngestError, parse_csv
from app.llm import get_provider
from app.rating import dim_excess_lb
from app.xlsx_ingest import load_xlsx

app = FastAPI(title="Parcel Spend (synthetic)", version="0.1.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"]
)
app.add_middleware(ops.RequestLogMiddleware)


@app.get("/ops/metrics")
def ops_metrics() -> dict:
    """Open on purpose: counters only, no tenant data."""
    return ops.snapshot()


def _rows(sql: str, params: dict) -> list[dict]:
    cur = get_conn().execute(sql, params)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/spend/by-carrier")
def spend_by_carrier(
    start_date: date = date(2026, 1, 1),
    end_date: date = date(2026, 12, 31),
    tenant: str = Depends(current_tenant),
) -> list[dict]:
    """Spend per carrier between start_date and end_date (both inclusive)."""
    return _rows(
        queries.get("spend_by_carrier"),
        {"tenant_id": tenant, "start_date": start_date, "end_date": end_date},
    )


@app.get("/spend/by-carrier.csv")
def spend_by_carrier_csv(
    start_date: date = date(2026, 1, 1),
    end_date: date = date(2026, 12, 31),
    tenant: str = Depends(current_tenant),
) -> Response:
    """Same data as /spend/by-carrier, as a CSV download."""
    rows = spend_by_carrier(start_date, end_date, tenant)
    return Response(
        rows_to_csv(rows),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="spend-by-carrier.csv"'},
    )


@app.get("/spend/surcharges")
def spend_surcharges(
    start_date: date = date(2026, 1, 1),
    end_date: date = date(2026, 12, 31),
    tenant: str = Depends(current_tenant),
) -> list[dict]:
    """Charge components per carrier between start_date and end_date (both inclusive)."""
    return _rows(
        queries.get("spend_surcharges"),
        {"tenant_id": tenant, "start_date": start_date, "end_date": end_date},
    )


@app.get("/reports/dim-weight")
def report_dim_weight(
    start_date: date = date(2026, 1, 1),
    end_date: date = date(2026, 12, 31),
    tenant: str = Depends(current_tenant),
) -> dict:
    """Shipments billed on dimensional weight (dim strictly above rounded-up actual)."""
    rows = _rows(
        queries.get("dim_weight_rows"),
        {"tenant_id": tenant, "start_date": start_date, "end_date": end_date},
    )
    hits = []
    spend = Decimal("0")
    for r in rows:
        excess = dim_excess_lb(r["actual_weight_lb"], r["length_in"], r["width_in"], r["height_in"])
        if excess > 0:
            hits.append((r["shipment_id"], excess))
            spend += Decimal(r["total_charge"])
    share = Decimal(len(hits) * 100) / len(rows) if rows else Decimal("0")
    hits.sort(key=lambda h: (-h[1], h[0]))
    return {
        "count": len(hits),
        "spend": str(spend.quantize(Decimal("0.01"))),
        "share_pct": str(share.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)),
        "top": [{"shipment_id": s, "excess_lb": e} for s, e in hits[:10]],
    }


@app.get("/spend/by-month")
def spend_by_month(tenant: str = Depends(current_tenant)) -> list[dict]:
    return _rows(queries.get("spend_by_month"), {"tenant_id": tenant})


@app.get("/shipments")
def list_shipments(limit: int = 50, tenant: str = Depends(current_tenant)) -> list[dict]:
    limit = max(1, min(limit, 500))
    return _rows(
        "SELECT * FROM shipments WHERE tenant_id = $tenant_id ORDER BY ship_date DESC LIMIT $limit",
        {"tenant_id": tenant, "limit": limit},
    )


@app.get("/shipments/{shipment_id}")
def get_shipment(shipment_id: str, tenant: str = Depends(current_tenant)) -> dict:
    rows = _rows(queries.get("shipment_by_id"), {"shipment_id": shipment_id, "tenant_id": tenant})
    if not rows:
        raise HTTPException(status_code=404, detail="not found")
    return rows[0]


@app.get("/spend/explain")
def spend_explain(
    start_date: date = date(2026, 1, 1),
    end_date: date = date(2026, 12, 31),
    tenant: str = Depends(current_tenant),
) -> dict:
    """Code computes the facts; the LLM only puts them into words."""
    rows = spend_by_carrier(start_date, end_date, tenant)
    total = sum((r["total_spend"] for r in rows), Decimal("0"))
    facts: dict = {"total_spend": str(total), "carriers": len(rows)}
    if rows and total:
        top = rows[0]
        facts["top_carrier"] = top["carrier"]
        facts["top_carrier_share_pct"] = str(
            (Decimal(top["total_spend"]) * 100 / total).quantize(Decimal("0.1"))
        )
    return {"facts": facts, **explain(facts, get_provider())}


Month = Annotated[str, Query(pattern=r"^(\d{3}[1-9]|\d{2}[1-9]0|\d[1-9]00|[1-9]000)-(0[1-9]|1[0-2])$")]
Budget = Annotated[Decimal, Query(gt=0, max_digits=14, decimal_places=2)]


def _budget_facts(month: str, budget: Decimal, as_of: date | None, tenant: str) -> dict:
    year, mon = int(month[:4]), int(month[5:])
    as_of = as_of or date.today()
    start = date(year, mon, 1)
    if as_of < start:
        raise HTTPException(status_code=422, detail="as_of is before the start of month")
    end = min(as_of, date(year, mon, budget_mod.days_in_month(year, mon)))
    rows = spend_by_carrier(start, end, tenant)
    spend = sum((Decimal(r["total_spend"]) for r in rows), Decimal("0"))
    return {"month": month, **budget_mod.budget_summary(year, mon, spend, budget, as_of)}


@app.get("/budget")
def get_budget(
    month: Month,
    budget: Budget,
    as_of: date | None = None,
    tenant: str = Depends(current_tenant),
) -> dict:
    """Linear month-end projection of this tenant's spend vs a budget."""
    return _budget_facts(month, budget, as_of, tenant)


@app.get("/budget/explain")
def budget_explain(
    month: Month,
    budget: Budget,
    as_of: date | None = None,
    tenant: str = Depends(current_tenant),
) -> dict:
    """Code computes the facts; the LLM only puts them into words."""
    facts = _budget_facts(month, budget, as_of, tenant)
    # Month label is a name, not digits, so it cannot tokenise as a number.
    facts["month"] = calendar.month_name[int(month[5:])]
    return {"facts": facts, **explain(facts, get_provider())}


MAX_CSV_BYTES = 5 * 1024 * 1024


@app.post("/ingest/csv")
async def ingest_csv(request: Request, tenant: str = Depends(current_tenant)) -> dict:
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_CSV_BYTES:
            raise HTTPException(status_code=413, detail="file too large")
    try:
        rows = parse_csv(bytes(data).decode("utf-8-sig"), tenant)
    except (IngestError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if rows:
        ids = sorted({r["shipment_id"] for r in rows})
        if _rows(queries.get("shipment_ids_owned_by_others"), {"tenant_id": tenant, "shipment_ids": ids}):
            raise HTTPException(status_code=422, detail="file contains a shipment id that cannot be used")
    _insert_shipments(rows)
    latest = max((r["ship_date"] for r in rows), default=None)
    return {"inserted": len(rows), "latest_ship_date": str(latest) if latest else None}


def _insert_shipments(rows: list[dict]) -> None:
    conn = get_conn()
    for r in rows:
        cols = list(r)
        conn.execute(
            f"INSERT OR REPLACE INTO shipments ({', '.join(cols)}) "  # noqa: S608
            f"VALUES ({', '.join('?' for _ in cols)})",
            [r[c] for c in cols],
        )


MAX_XLSX_BYTES = 5 * 1024 * 1024


@app.post("/ingest/xlsx")
async def ingest_xlsx(
    request: Request,
    mapping: Annotated[str, Query(pattern=r"^[a-z0-9_]+$")],
    tenant: str = Depends(current_tenant),
) -> dict:
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_XLSX_BYTES:
            raise HTTPException(status_code=413, detail="file too large")
    try:
        res = load_xlsx(mapping, bytes(data), tenant)
    except IngestError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    rows, rejected = [], list(res["rejected"])
    for r in res["rows"]:
        owners = _rows(queries.get("shipment_owner"), {"shipment_id": r["shipment_id"]})
        if any(o["tenant_id"] != tenant for o in owners):
            rejected.append(
                {"row": r["_row"], "field": "shipment_id", "reason": "shipment id belongs to another tenant"}
            )
        else:
            r.pop("_row")
            rows.append(r)
    _insert_shipments(rows)
    footer = {k: str(v) if isinstance(v, Decimal) else v for k, v in res["footer"].items()}
    return {"rows_ok": len(rows), "rejected": rejected, "footer": footer}
