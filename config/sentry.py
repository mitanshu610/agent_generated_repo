from __future__ import annotations

from typing import Optional


def configure_sentry(settings: Optional[object] = None) -> None:
    """Configure Sentry if enabled.

    This is a no-op unless a non-empty DSN is provided.
    Wrapped in try/except so missing optional dependency doesn't break startup.
    """

    dsn = getattr(settings, "sentry_dsn", None) if settings is not None else None
    if not dsn:
        return

    try:
        import sentry_sdk
        from sentry_sdk.integrations.asgi import SentryAsgiMiddleware

        # Init SDK
        sentry_sdk.init(
            dsn=dsn,
            environment=getattr(settings, "sentry_environment", None) or None,
        )

        # NOTE: Middleware attachment is typically done in app factory; we keep init here.
        # If you want middleware: app.add_middleware(SentryAsgiMiddleware)
        _ = SentryAsgiMiddleware  # avoid unused import warnings
    except Exception:
        # Don't fail application startup due to monitoring.
        return
