from __future__ import annotations

from fastapi import APIRouter, Request

from app.routing import CustomRequestRoute
from app.common.responses import APIResponse

# Import your module routers here as you add modules.
# Example:
# from some_module.routes import some_module_router


def build_api_router() -> APIRouter:
    api_router = APIRouter()

    health_router = APIRouter(route_class=CustomRequestRoute)

    @health_router.get("/_healthz", include_in_schema=False)
    async def healthz(request: Request) -> APIResponse[dict]:
        request_id = getattr(request.state, "correlation_id", None)
        return APIResponse.success_response({"status": "ok"}, request_id=request_id)

    @health_router.get("/_readyz", include_in_schema=False)
    async def readyz(request: Request) -> APIResponse[dict]:
        request_id = getattr(request.state, "correlation_id", None)
        return APIResponse.success_response({"status": "ready"}, request_id=request_id)

    api_router.include_router(health_router)

    v1_router = APIRouter(prefix="/v1.0", route_class=CustomRequestRoute)

    # v1_router.include_router(some_module_router, prefix="/some", tags=["some"])

    api_router.include_router(v1_router)
    return api_router


api_router = build_api_router()
