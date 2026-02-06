# =============================================================================
# app/server.py
# =============================================================================
"""
Uvicorn server startup.

Configures and starts the uvicorn server with settings from config.
"""
import uvicorn

from config.settings import loaded_config


def main() -> None:
    """
    Start the uvicorn server.

    Configuration is loaded from environment variables via loaded_config.
    """
    uvicorn.run(
        "app.application:get_app",
        workers=loaded_config.workers_count,
        host=loaded_config.host,
        port=loaded_config.port,
        reload=loaded_config.debug and loaded_config.is_local,
        factory=True,
    )


if __name__ == "__main__":
    main()
