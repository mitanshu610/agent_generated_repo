import asyncio

import uvicorn

from config import settings


def main() -> None:
    """CLI entrypoint for running the API with uvicorn."""

    uvicorn.run(
        "app.application:get_app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        factory=True,
    )


if __name__ == "__main__":
    # Keep parity with tools that expect a runnable module.
    asyncio.run(asyncio.to_thread(main))
