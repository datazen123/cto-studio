"""SQL registry. Written in DuckDB dialect; every query must transpile to BigQuery.

Queries use $named parameters. `to_bigquery` is checked in CI for every entry.
"""

import sqlglot

SHIPMENT_COLUMNS = (
    "shipment_id",
    "tenant_id",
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
    "total_charge",
)

QUERIES: dict[str, str] = {
    "list_shipments": """
        SELECT * FROM shipments WHERE tenant_id = $tenant_id ORDER BY ship_date DESC LIMIT $limit
    """,
    "shipment_insert": (
        f"INSERT OR REPLACE INTO shipments ({', '.join(SHIPMENT_COLUMNS)}) "  # noqa: S608
        f"VALUES ({', '.join('?' for _ in SHIPMENT_COLUMNS)})"
    ),
    "spend_by_carrier": """
        SELECT carrier,
               COUNT(*) AS shipments,
               SUM(total_charge) AS total_spend,
               ROUND(SUM(total_charge) / COUNT(*), 2) AS avg_cost
        FROM shipments
        WHERE tenant_id = $tenant_id
          AND ship_date >= $start_date
          AND ship_date <= $end_date
        GROUP BY carrier
        ORDER BY total_spend DESC
    """,
    "spend_surcharges": """
        SELECT carrier,
               CAST(SUM(base_charge) AS DECIMAL(18, 2)) AS base,
               CAST(SUM(fuel_surcharge) AS DECIMAL(18, 2)) AS fuel,
               CAST(SUM(residential_surcharge) AS DECIMAL(18, 2)) AS residential,
               CAST(SUM(das_surcharge) AS DECIMAL(18, 2)) AS das,
               CAST(SUM(base_charge + fuel_surcharge + residential_surcharge + das_surcharge)
                    AS DECIMAL(18, 2)) AS total,
               CAST(COALESCE(ROUND(
                   100 * SUM(fuel_surcharge + residential_surcharge + das_surcharge)
                   / NULLIF(SUM(base_charge + fuel_surcharge + residential_surcharge
                                + das_surcharge), 0), 1), 0) AS DECIMAL(5, 1)) AS surcharge_share_pct
        FROM shipments
        WHERE tenant_id = $tenant_id
          AND ship_date >= $start_date
          AND ship_date <= $end_date
        GROUP BY carrier
        ORDER BY total DESC
    """,
    "dim_weight_rows": """
        SELECT shipment_id,
               actual_weight_lb,
               length_in,
               width_in,
               height_in,
               total_charge
        FROM shipments
        WHERE tenant_id = $tenant_id
          AND ship_date >= $start_date
          AND ship_date <= $end_date
    """,
    "shipment_owner": """
        SELECT tenant_id
        FROM shipments
        WHERE shipment_id = $shipment_id
    """,
    "shipment_ids_owned_by_others": """
        SELECT DISTINCT shipment_id
        FROM shipments
        WHERE tenant_id <> $tenant_id
          AND shipment_id IN (SELECT UNNEST($shipment_ids))
    """,
    "shipment_by_id": """
        SELECT *
        FROM shipments
        WHERE shipment_id = $shipment_id
          AND tenant_id = $tenant_id
    """,
    "spend_by_month": """
        SELECT strftime(ship_date, '%Y-%m') AS month,
               COUNT(*) AS shipments,
               SUM(total_charge) AS total_spend
        FROM shipments
        WHERE tenant_id = $tenant_id
        GROUP BY month
        ORDER BY month
    """,
}


def get(name: str) -> str:
    return QUERIES[name]


def to_bigquery(sql: str) -> str:
    """Transpile DuckDB SQL to BigQuery Standard SQL."""
    return sqlglot.transpile(sql, read="duckdb", write="bigquery", pretty=True)[0]
