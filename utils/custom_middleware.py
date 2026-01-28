"""Custom middleware utilities.

Includes security headers middleware and safe request-body preview utility.
"""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import Request


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response


async def safe_read_body(request: Request, limit_bytes: int = 4096) -> bytes:
    """Safely read request body up to limit.

    Uses try/except to avoid propagating errors from body parsing.
    """
    try:
        body = await request.body()
        return body[:limit_bytes]
    except Exception:
        return b""
