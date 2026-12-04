"""Billable-weight rules. Code computes every number; the LLM only explains them."""

import math

# Dimensional-weight divisor (cubic inches per pound) used by the synthetic carriers.
DIM_DIVISOR = 139


def dim_weight_lb(length_in: float, width_in: float, height_in: float) -> int:
    """Dimensional weight in whole pounds.

    Carriers bill dimensional weight rounded UP to the next whole pound.
    """
    raw = (length_in * width_in * height_in) / DIM_DIVISOR
    return math.ceil(round(raw, 9))


def actual_billable_lb(actual_lb: float) -> int:
    """Actual weight rounded UP to the next whole pound."""
    return math.ceil(actual_lb)


def dim_excess_lb(actual_lb: float, length_in: float, width_in: float, height_in: float) -> int:
    """Pounds by which dim weight exceeds rounded-up actual weight (never negative)."""
    return max(dim_weight_lb(length_in, width_in, height_in) - actual_billable_lb(actual_lb), 0)


def billable_weight_lb(actual_lb: float, length_in: float, width_in: float, height_in: float) -> int:
    """Billable weight = the larger of actual weight (rounded up) and dim weight."""
    return max(actual_billable_lb(actual_lb), dim_weight_lb(length_in, width_in, height_in))
