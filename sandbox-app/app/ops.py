"""Request logging and in-process counters (no payloads, headers, query strings or secrets)."""

import json
import logging
import math
import re
import threading
import time
import uuid
from collections import deque
from contextvars import ContextVar
from dataclasses import dataclass

logger = logging.getLogger("app.request")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)

_REQUEST_ID = re.compile(r"[A-Za-z0-9-]{1,64}")

_lock = threading.Lock()
_counts = {"requests": 0, "4xx": 0, "5xx": 0, "llm_calls": 0, "llm_failures": 0}
_latencies: deque = deque(maxlen=1000)


@dataclass
class RequestState:
    """Mutable per-request accumulator, shared with worker threads through a ContextVar."""

    tenant: str | None = None
    llm_calls: int = 0
    llm_ms: float = 0.0


_state: ContextVar[RequestState | None] = ContextVar("request_state", default=None)


def reset() -> None:
    with _lock:
        for k in _counts:
            _counts[k] = 0
        _latencies.clear()


def record_latency(ms: float) -> None:
    with _lock:
        _latencies.append(ms)


def p95(samples) -> float:
    """Nearest-rank 95th percentile; 0 for no samples."""
    ordered = sorted(samples)
    if not ordered:
        return 0
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def snapshot() -> dict:
    with _lock:
        return {**_counts, "p95_ms": p95(_latencies)}


def record_request(status: int, ms: float) -> None:
    with _lock:
        _counts["requests"] += 1
        if 400 <= status < 500:
            _counts["4xx"] += 1
        elif status >= 500:
            _counts["5xx"] += 1
        _latencies.append(ms)


def record_llm(ms: float, failed: bool) -> None:
    with _lock:
        _counts["llm_calls"] += 1
        if failed:
            _counts["llm_failures"] += 1
    state = _state.get()
    if state is not None:
        state.llm_calls += 1
        state.llm_ms += ms


def set_tenant(tenant: str) -> None:
    state = _state.get()
    if state is not None:
        state.tenant = tenant


def safe_request_id(raw: str | None) -> str:
    if raw and _REQUEST_ID.fullmatch(raw):
        return raw
    return str(uuid.uuid4())


def log_request(request_id: str, route: str, status: int, ms: float, state: RequestState) -> None:
    logger.info(
        json.dumps(
            {
                "event": "request",
                "request_id": request_id,
                "route": route,
                "status": status,
                "ms": round(ms, 2),
                "tenant": state.tenant,
                "llm_calls": state.llm_calls,
                "llm_ms": round(state.llm_ms, 2),
            }
        )
    )


class RequestLogMiddleware:
    """Pure-ASGI middleware: request id, one JSON log line, counters."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        raw = None
        for k, v in scope["headers"]:
            if k == b"x-request-id":
                raw = v.decode("latin-1")
                break
        request_id = safe_request_id(raw)
        state = RequestState()
        token = _state.set(state)
        status = 500
        start = time.perf_counter()

        async def send_wrapper(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = [*message["headers"], (b"x-request-id", request_id.encode())]
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except BaseException:
            status = 500
            raise
        finally:
            ms = (time.perf_counter() - start) * 1000
            route = getattr(scope.get("route"), "path", None) or "unmatched"
            record_request(status, ms)
            log_request(request_id, route, status, ms, state)
            _state.reset(token)
