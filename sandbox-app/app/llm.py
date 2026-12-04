"""LLM provider switch: fake (default, offline), gemini, claude.

Providers only receive pre-computed facts and return prose. They never compute numbers.
"""

import json
import os
from typing import Protocol

import httpx

from app.config import Settings, get_settings

SYSTEM = (
    "You explain parcel-spend numbers to a non-technical reader. Use ONLY the numbers in the "
    "FACTS JSON, copied exactly. Do not calculate new numbers. Two or three short sentences."
)


class Provider(Protocol):
    name: str

    def explain(self, facts: dict) -> str: ...


class FakeProvider:
    """Deterministic template. Used in tests, CI and demos without keys."""

    name = "fake"

    def explain(self, facts: dict) -> str:
        if "projected_month_end" in facts:
            return (
                f"{facts['month']} spend is projected to end at ${facts['projected_month_end']}, "
                f"{facts['percent_used']}% of the ${facts['budget']} budget used so far. "
                f"That is ${facts['projected_over_by']} {facts['direction']} budget."
            )
        top = facts.get("top_carrier")
        total = facts.get("total_spend")
        share = facts.get("top_carrier_share_pct")
        return (
            f"Total spend was ${total}. {top} was the largest carrier at {share}% of spend."
            if top
            else f"Total spend was ${total}."
        )


class GeminiProvider:
    name = "gemini"

    def __init__(self, model: str):
        self.model = model

    def explain(self, facts: dict) -> str:
        key = os.environ["GEMINI_API_KEY"]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body = {
            "system_instruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"parts": [{"text": "FACTS: " + json.dumps(facts)}]}],
        }
        r = httpx.post(url, json=body, headers={"x-goog-api-key": key}, timeout=30)
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()


class ClaudeProvider:
    name = "claude"

    def __init__(self, model: str):
        self.model = model

    def explain(self, facts: dict) -> str:
        key = os.environ["ANTHROPIC_API_KEY"]
        body = {
            "model": self.model,
            "max_tokens": 300,
            "system": SYSTEM,
            "messages": [{"role": "user", "content": "FACTS: " + json.dumps(facts)}],
        }
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        r = httpx.post("https://api.anthropic.com/v1/messages", json=body, headers=headers, timeout=30)
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json()["content"]).strip()


def get_provider(settings: Settings | None = None) -> Provider:
    s = settings or get_settings()
    if s.llm_provider == "gemini":
        return GeminiProvider(s.gemini_model)
    if s.llm_provider == "claude":
        return ClaudeProvider(s.claude_model)
    return FakeProvider()
