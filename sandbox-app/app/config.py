"""Runtime settings, read from environment variables. No secrets live in code."""

import os
from dataclasses import dataclass, field


def _parse_keys(raw: str) -> dict[str, str]:
    """API_KEYS="key1:tenant-a,key2:tenant-b" -> {"key1": "tenant-a", ...}."""
    out: dict[str, str] = {}
    for pair in filter(None, (p.strip() for p in raw.split(","))):
        key, _, tenant = pair.partition(":")
        if key and tenant:
            out[key] = tenant
    return out


@dataclass(frozen=True)
class Settings:
    llm_provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "fake"))
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
    claude_model: str = field(default_factory=lambda: os.getenv("CLAUDE_MODEL", "claude-haiku-5-5"))
    # Demo keys only. Real deployments set API_KEYS from a secret manager.
    api_keys: dict[str, str] = field(
        default_factory=lambda: _parse_keys(
            os.getenv("API_KEYS", "demo-key-a:tenant-demo-a,demo-key-b:tenant-demo-b")
        )
    )
    seed: int = field(default_factory=lambda: int(os.getenv("SYNTH_SEED", "42")))


def get_settings() -> Settings:
    return Settings()
