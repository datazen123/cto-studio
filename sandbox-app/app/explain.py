"""Explain computed facts in prose, then verify every number the model wrote."""

import re
import time
from decimal import Decimal

from app import ops
from app.llm import FakeProvider, Provider

_NUM = re.compile(r"-?\d[\d,]*\.?\d*")


def _numbers(text: str) -> set[Decimal]:
    out = set()
    for m in _NUM.findall(text):
        try:
            out.add(Decimal(m.replace(",", "")).normalize())
        except ArithmeticError:
            continue
    return out


def verify(text: str, facts: dict) -> list[str]:
    """Return numbers in `text` that do not appear in `facts` (empty list = verified)."""
    allowed = _numbers(" ".join(str(v) for v in facts.values()))
    return sorted(str(n) for n in _numbers(text) - allowed)


def explain(facts: dict, provider: Provider) -> dict:
    start = time.perf_counter()
    try:
        text = provider.explain(facts)
    except Exception:
        ops.record_llm((time.perf_counter() - start) * 1000, failed=True)
        raise
    ops.record_llm((time.perf_counter() - start) * 1000, failed=False)
    unverified = verify(text, facts)
    if unverified:
        # Never show a number the code did not compute. Fall back to the template.
        return {
            "text": FakeProvider().explain(facts),
            "provider": provider.name,
            "verified": False,
            "rejected_numbers": unverified,
        }
    return {"text": text, "provider": provider.name, "verified": True, "rejected_numbers": []}
