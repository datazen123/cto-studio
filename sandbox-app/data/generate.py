"""SYNTHETIC data generator. Every carrier, tenant and shipment here is invented.

Deterministic for a given seed, so tests and demos are reproducible.
"""

import random
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

CARRIERS = {
    # name: (base rate per billable lb, per-zone add, fuel %)
    "Synthetic Carrier Alpha": (1.10, 0.85, 0.155),
    "Synthetic Carrier Bravo": (0.95, 0.95, 0.162),
    "Synthetic Carrier Charlie": (1.30, 0.60, 0.148),
}
SERVICES = ["Ground", "Express", "Economy"]
SERVICE_MULT = {"Ground": 1.0, "Express": 1.9, "Economy": 0.82}
TENANTS = ["tenant-demo-a", "tenant-demo-b"]
DIM_DIVISOR = 139


def _money(x: float) -> Decimal:
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def generate_shipments(n: int = 2400, seed: int = 42, start: date = date(2026, 1, 1)) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        carrier = rng.choice(list(CARRIERS))
        rate, zone_add, fuel_pct = CARRIERS[carrier]
        service = rng.choices(SERVICES, weights=[70, 15, 15])[0]
        zone = rng.randint(2, 8)
        residential = rng.random() < 0.6
        actual = round(rng.uniform(0.4, 38.0), 1)
        dims = sorted((round(rng.uniform(4, 30), 0) for _ in range(3)), reverse=True)
        length, width, height = dims
        dim_w = -(-(length * width * height) // DIM_DIVISOR)  # ceil
        billable = max(-(-actual // 1), dim_w)
        base = (rate * billable + zone_add * zone) * SERVICE_MULT[service]
        fuel = base * fuel_pct
        resi = 5.15 if residential else 0.0
        das = 3.95 if rng.random() < 0.08 else 0.0
        base_m, fuel_m, resi_m, das_m = _money(base), _money(fuel), _money(resi), _money(das)
        rows.append(
            {
                "shipment_id": f"SYN-{i:06d}",
                "tenant_id": TENANTS[i % len(TENANTS)],
                "ship_date": start + timedelta(days=rng.randint(0, 333)),
                "carrier": carrier,
                "service": service,
                "zone": zone,
                "is_residential": residential,
                "actual_weight_lb": actual,
                "length_in": length,
                "width_in": width,
                "height_in": height,
                "base_charge": base_m,
                "fuel_surcharge": fuel_m,
                "residential_surcharge": resi_m,
                "das_surcharge": das_m,
                "total_charge": base_m + fuel_m + resi_m + das_m,
            }
        )
    return rows


if __name__ == "__main__":
    import csv
    import sys

    rows = generate_shipments()
    w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
