"""Budget tracker math: linear month-end run-rate vs a budget. Pure Decimal, no I/O."""

import calendar
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
TENTH = Decimal("0.1")


def days_in_month(year: int, month: int) -> int:
    return calendar.monthrange(year, month)[1]


def elapsed_days(year: int, month: int, as_of: date) -> int:
    """Days of the month elapsed as of `as_of`, clamped to [0, days_in_month]."""
    if (as_of.year, as_of.month) < (year, month):
        return 0
    if (as_of.year, as_of.month) > (year, month):
        return days_in_month(year, month)
    return min(as_of.day, days_in_month(year, month))


def project_month_end(spend: Decimal, elapsed: int, total_days: int) -> Decimal:
    """spend * total_days / elapsed (multiply first), rounded half up to cents."""
    if elapsed <= 0:
        return Decimal("0.00")
    return (spend * total_days / elapsed).quantize(CENT, rounding=ROUND_HALF_UP)


def percent_used(spend: Decimal, budget: Decimal) -> Decimal:
    return (spend * 100 / budget).quantize(TENTH, rounding=ROUND_HALF_UP)


def budget_summary(year: int, month: int, spend: Decimal, budget: Decimal, as_of: date) -> dict:
    """All budget numbers as strings, computed by code."""
    total_days = days_in_month(year, month)
    elapsed = elapsed_days(year, month, as_of)
    projected = project_month_end(spend, elapsed, total_days)
    gap = projected - budget
    return {
        "budget": str(budget.quantize(CENT, rounding=ROUND_HALF_UP)),
        "spend_to_date": str(spend.quantize(CENT, rounding=ROUND_HALF_UP)),
        "days_elapsed": elapsed,
        "days_in_month": total_days,
        "percent_used": str(percent_used(spend, budget)),
        "projected_month_end": str(projected),
        "projected_over_by": str(abs(gap)),
        "direction": "over" if gap > 0 else "under",
    }
