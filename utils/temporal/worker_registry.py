# =============================================================================
# utils/temporal/worker_registry.py
# =============================================================================
"""
Global registry for Temporal workers.

Workers register themselves at import time using the @register_worker decorator.
The registry allows the entrypoint to discover and run workers by name.

Usage:
    # In module_name/temporal/workers.py:
    from utils.temporal.worker_registry import register_worker

    @register_worker("my_worker")
    async def run_my_worker():
        # Worker implementation
        pass

    # In entrypoint.py:
    from utils.temporal.worker_registry import list_worker_names, get_worker
    worker_func = get_worker("my_worker")
    await worker_func()
"""
import sys
from typing import Any, Callable, Dict, List


class WorkerRegistry:
    """
    Global registry for Temporal workers.

    Maintains a dictionary of registered workers and provides
    methods to register and retrieve workers.
    """

    def __init__(self):
        self._workers: Dict[str, Callable] = {}

    def register(self, name: str, worker_func: Callable) -> None:
        """
        Register a worker function with the given name.

        Args:
            name: The name to register the worker under
            worker_func: The async worker function to register
        """
        if name in self._workers:
            print(
                f"WARNING: Worker '{name}' is already registered. Overwriting.",
                file=sys.stderr,
                flush=True
            )

        self._workers[name] = worker_func

    def get(self, name: str) -> Callable | None:
        """Get a registered worker by name."""
        return self._workers.get(name)

    def get_all(self) -> Dict[str, Callable]:
        """Get all registered workers."""
        return self._workers.copy()

    def list_workers(self) -> List[str]:
        """Get a list of all registered worker names."""
        return list(self._workers.keys())


# Global registry instance
_global_registry = WorkerRegistry()


# =============================================================================
# Decorator for Worker Registration
# =============================================================================

def register_worker(name: str) -> Callable:
    """
    Decorator to register a worker function in the global registry.

    Usage:
        @register_worker("my_worker")
        async def my_worker():
            # Worker implementation
            pass

    Args:
        name: The name to register the worker under

    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        _global_registry.register(name, func)
        return func
    return decorator


# =============================================================================
# Registry Access Functions
# =============================================================================

def get_worker(name: str) -> Callable | None:
    """Get a registered worker by name."""
    return _global_registry.get(name)


def get_all_workers() -> Dict[str, Callable]:
    """Get all registered workers."""
    return _global_registry.get_all()


def list_worker_names() -> List[str]:
    """Get a list of all registered worker names."""
    return _global_registry.list_workers()
