"""API-key auth (stand-in for Clerk in the real product). Maps a key to a tenant."""

from fastapi import Header, HTTPException

from app import ops
from app.config import get_settings


def current_tenant(x_api_key: str = Header(default="")) -> str:
    tenant = get_settings().api_keys.get(x_api_key)
    if not tenant:
        raise HTTPException(status_code=401, detail="invalid or missing API key")
    ops.set_tenant(tenant)
    return tenant
