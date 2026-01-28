from fastapi.routing import APIRoute


class CustomRequestRoute(APIRoute):
    """Extension hook for custom per-route behavior (timing, metrics, etc.)."""

    pass
