# =============================================================================
# app/router.py
# =============================================================================
"""
Main API router that aggregates all module routers.

Defines health check endpoints and versioned API routes.
"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from config.settings import loaded_config


# =============================================================================
# Health Check Endpoints
# =============================================================================

async def healthz():
    """
    Liveness probe - returns 200 if process is alive.

    Used by Kubernetes for liveness checks.
    """
    return JSONResponse(status_code=200, content={"success": True})


async def readyz():
    """
    Readiness probe - returns 200 only if dependencies are ready.

    Checks database connectivity.
    Used by Kubernetes for readiness checks.
    """
    try:
        from utils.connection_handler import get_connection_handler_for_app
        from sqlalchemy import text

        async with get_connection_handler_for_app() as conn:
            await conn.session.execute(text("SELECT 1"))

        return JSONResponse(status_code=200, content={"success": True})
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={"success": False, "error": str(e)}
        )


# =============================================================================
# Main API Router
# =============================================================================

api_router = APIRouter()


# =============================================================================
# Versioned API Routes (v1.0)
# =============================================================================

api_router_v1 = APIRouter(prefix='/v1.0')

# Import and include module routers
if loaded_config.server_type == "public":
    from orchestration.routes import router as orchestration_router
    api_router_v1.include_router(orchestration_router)


# =============================================================================
# Health Check Routes (no prefix, not in OpenAPI schema)
# =============================================================================

api_router_healthz = APIRouter()
api_router_healthz.add_api_route(
    "/_healthz",
    methods=['GET'],
    endpoint=healthz,
    include_in_schema=False
)
api_router_healthz.add_api_route(
    "/_readyz",
    methods=['GET'],
    endpoint=readyz,
    include_in_schema=False
)


# =============================================================================
# Assemble All Routers
# =============================================================================

api_router.include_router(api_router_healthz)  # Health checks at root
api_router.include_router(api_router_v1)       # Versioned API at /v1.0
