# =============================================================================
# app/application.py
# =============================================================================
"""
FastAPI application factory.

Creates and configures the FastAPI application with lifespan,
middleware, and routers.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import make_asgi_app

from app.router import api_router
from utils.load_config import run_on_startup, run_on_exit


# =============================================================================
# Lifespan Context Manager
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.

    - run_on_startup: Initialize logging, DB connections, observability
    - run_on_exit: Cleanup resources, close connections
    """
    await run_on_startup()
    yield
    await run_on_exit()


# =============================================================================
# Application Factory
# =============================================================================

def get_app() -> FastAPI:
    """
    Create and configure FastAPI application.

    This is the main constructor called by uvicorn.

    Returns:
        Configured FastAPI application
    """
    app = FastAPI(
        debug=True,
        title="Market Analyst",
        description="Multi-agent trading analysis framework",
        version="1.0.0",
        docs_url="/api-reference",
        openapi_url="/openapi.json",
        lifespan=lifespan,
        root_path="/"
    )

    # =========================================================================
    # Middleware (order matters - first added = last executed)
    # =========================================================================

    # CORS - Configure allowed origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure per environment in production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # =========================================================================
    # Routers
    # =========================================================================

    app.include_router(api_router)

    # =========================================================================
    # Prometheus Metrics
    # =========================================================================

    metrics_app = make_asgi_app()
    app.mount("/metrics", metrics_app)

    return app
