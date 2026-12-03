"""SQL registry. Written in DuckDB dialect; every query must transpile to BigQuery.

Queries use $named parameters. `to_bigquery` is checked in CI for every entry.
"""

import sqlglot

QUERIES: dict[str, str] = {
    "spend_by_carrier": """
        SELECT carrier,
               COUNT(*) AS shipments,
               SUM(total_charge) AS total_spend,
               ROUND(SUM(total_charge) / COUNT(*), 2) AS avg_cost
        FROM shipments
        WHERE tenant_id = $tenant_id
          AND ship_date >= $start_date
          AND ship_date < $end_date
        GROUP BY carrier
        ORDER BY total_spend DESC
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
    "spend_by_week": """
        SELECT date_trunc('week', ship_date) AS week,
               COUNT(*) AS shipments,
               SUM(total_charge) AS total_spend
        FROM shipmnets
        WHERE tenant_id = $tenant_id
        GROUP BY week
        ORDER BY week
    """,
}


def get(name: str) -> str:
    return QUERIES[name]


def to_bigquery(sql: str) -> str:
    """Transpile DuckDB SQL to BigQuery Standard SQL."""
    return sqlglot.transpile(sql, read="duckdb", write="bigquery", pretty=True)[0]
