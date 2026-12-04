"""Parcel Spend API (SYNTHETIC test product)."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from app import queries
from app.auth import current_tenant
from app.csv_export import rows_to_csv
from app.db import get_conn
from app.explain import explain
from app.ingest import IngestError, parse_csv
from app.llm import get_provider
from app.rating import dim_excess_lb

app = FastAPI(title="Parcel Spend (synthetic)", version="0.1.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"]
)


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
    rows = _rows("SELECT * FROM shipments WHERE shipment_id = $sid", {"sid": shipment_id})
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


@app.post("/ingest/csv")
async def ingest_csv(request: Request, tenant: str = Depends(current_tenant)) -> dict:
    text = (await request.body()).decode("utf-8-sig")
    try:
        rows = parse_csv(text, tenant)
    except IngestError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    conn = get_conn()
    for r in rows:
        cols = list(r)
        conn.execute(
            f"INSERT OR REPLACE INTO shipments ({', '.join(cols)}) "  # noqa: S608
            f"VALUES ({', '.join('?' for _ in cols)})",
            [r[c] for c in cols],
        )
    latest = max((r["ship_date"] for r in rows), default=None)
    return {"inserted": len(rows), "latest_ship_date": str(latest) if latest else None}
