from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.middleware.correlation_id import CorrelationIDMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.router import api_router
from config import settings
from config.sentry import configure_sentry


def get_app() -> FastAPI:
    """FastAPI app factory."""

    configure_sentry(settings)

    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        docs_url=settings.docs_url,
        openapi_url=settings.openapi_url,
        root_path=settings.root_path,
    )

    # Middleware
    app.add_middleware(CorrelationIDMiddleware)

    allowed_origins = ["*"] if settings.env == "local" else settings.cors_allow_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_allow_methods,
        allow_headers=settings.cors_allow_headers,
    )

    if settings.add_security_headers:
        app.add_middleware(SecurityHeadersMiddleware)

    # Routing
    app.include_router(api_router)

    return app
