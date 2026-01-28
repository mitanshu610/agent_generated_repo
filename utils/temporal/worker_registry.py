from __future__ import annotations

import sys
from typing import Any, Callable, Dict


class WorkerRegistry:
    """Global registry for Temporal worker runnables."""

    def __init__(self) -> None:
        self._workers: Dict[str, Any] = {}

    def register(self, name: str, worker_func: Callable) -> None:
        if name in self._workers:
            print(
                f"WARNING: Worker '{name}' is already registered. Overwriting.",
                file=sys.stderr,
                flush=True,
            )
        self._workers[name] = worker_func
        print(f"Registered worker: {name}", file=sys.stderr, flush=True)

    def get(self, name: str):
        return self._workers.get(name)

    def get_all(self) -> Dict[str, Any]:
        return self._workers.copy()

    def list_workers(self) -> list[str]:
        return list(self._workers.keys())


_global_registry = WorkerRegistry()


def register_worker(name: str):
    """Decorator to register a worker runnable in the global registry."""

    def decorator(func: Callable):
        _global_registry.register(name, func)
        return func

    return decorator


def get_worker(name: str) -> Callable | None:
    return _global_registry.get(name)


def get_all_workers() -> Dict[str, Callable]:
    return _global_registry.get_all()


def list_worker_names() -> list[str]:
    return _global_registry.list_workers()
