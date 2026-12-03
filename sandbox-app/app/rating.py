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


def billable_weight_lb(actual_lb: float, length_in: float, width_in: float, height_in: float) -> int:
    """Billable weight = the larger of actual weight (rounded up) and dim weight."""
    actual_whole = int(actual_lb) if actual_lb == int(actual_lb) else int(actual_lb) + 1
    return max(actual_whole, dim_weight_lb(length_in, width_in, height_in))
