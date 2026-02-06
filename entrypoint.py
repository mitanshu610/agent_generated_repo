# =============================================================================
# entrypoint.py
# =============================================================================
"""
Main entry point for the application.

Handles both server and Temporal worker modes based on MODE environment variable.
"""
import sys

# CRITICAL: Import all Temporal worker modules at startup
# This registers workers with the worker registry
# noqa: F401 suppresses "imported but unused" warnings
import orchestration.temporal.workers  # noqa: F401

from config.settings import loaded_config
from utils.temporal.worker_registry import list_worker_names


# =============================================================================
# Server Mode
# =============================================================================

if loaded_config.mode == "server":
    from app.server import main as start_server

    if __name__ == "__main__":
        start_server()

# =============================================================================
# Temporal Worker Mode
# =============================================================================

elif loaded_config.mode in list_worker_names():
    try:
        import asyncio
        from utils.temporal.health import run_worker

        print(f"Starting Temporal Worker: {loaded_config.mode}")
        asyncio.run(run_worker(loaded_config.mode))
    except Exception as e:
        print(f"ENTRYPOINT: Error message: {e}", file=sys.stderr, flush=True)
        import traceback
        print("ENTRYPOINT: Full traceback:", file=sys.stderr, flush=True)
        traceback.print_exc()

# =============================================================================
# Unknown Mode
# =============================================================================

else:
    available_modes = ["server"] + list_worker_names()
    print(
        f"ENTRYPOINT: Unknown mode '{loaded_config.mode}'",
        file=sys.stderr,
        flush=True
    )
    print(
        f"ENTRYPOINT: Available modes: {available_modes}",
        file=sys.stderr,
        flush=True
    )
    sys.exit(1)
