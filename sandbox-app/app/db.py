"""DuckDB connection loaded with SYNTHETIC shipments. Same SQL transpiles to BigQuery."""

import csv
import functools
import tempfile
from pathlib import Path

import duckdb

from app.config import get_settings
from data.generate import generate_shipments

SCHEMA = """
CREATE TABLE shipments (
    shipment_id VARCHAR PRIMARY KEY,
    tenant_id VARCHAR NOT NULL,
    ship_date DATE NOT NULL,
    carrier VARCHAR NOT NULL,
    service VARCHAR NOT NULL,
    zone INTEGER NOT NULL,
    is_residential BOOLEAN NOT NULL,
    actual_weight_lb DOUBLE NOT NULL,
    length_in DOUBLE NOT NULL,
    width_in DOUBLE NOT NULL,
    height_in DOUBLE NOT NULL,
    base_charge DECIMAL(10, 2) NOT NULL,
    fuel_surcharge DECIMAL(10, 2) NOT NULL,
    residential_surcharge DECIMAL(10, 2) NOT NULL,
    das_surcharge DECIMAL(10, 2) NOT NULL,
    total_charge DECIMAL(10, 2) NOT NULL
)
"""

_conn: duckdb.DuckDBPyConnection | None = None


@functools.lru_cache(maxsize=4)
def _synthetic_csv(seed: int) -> Path:
    """Write the synthetic rows to a temp CSV once; loading via COPY is ~100x faster."""
    rows = generate_shipments(seed=seed)
    path = Path(tempfile.gettempdir()) / f"parcel_spend_synthetic_{seed}.csv"
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return path


def build_connection(rows: list[dict] | None = None) -> duckdb.DuckDBPyConnection:
    conn = duckdb.connect(":memory:")
    conn.execute(SCHEMA)
    if rows is None:
        conn.execute("COPY shipments FROM ? (HEADER)", [str(_synthetic_csv(get_settings().seed))])
    elif rows:
        cols = list(rows[0].keys())
        placeholders = ", ".join("?" for _ in cols)
        conn.executemany(
            f"INSERT INTO shipments ({', '.join(cols)}) VALUES ({placeholders})",  # noqa: S608
            [tuple(r[c] for c in cols) for r in rows],
        )
    return conn


def get_conn() -> duckdb.DuckDBPyConnection:
    global _conn
    if _conn is None:
        _conn = build_connection()
    return _conn


def reset_conn(conn: duckdb.DuckDBPyConnection | None = None) -> None:
    global _conn
    _conn = conn
