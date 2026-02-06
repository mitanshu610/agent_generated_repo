# =============================================================================
# utils/circuit_breaker.py
# =============================================================================
"""
Circuit breaker implementation using aiobreaker with Prometheus metrics.

Circuit breakers protect against cascading failures from external services.

Usage:
    from utils.circuit_breaker import circuit_breaker, get_circuit_breaker

    # Pattern 1: Decorator
    @circuit_breaker("openai", fail_max=3, reset_timeout=60)
    async def call_openai(prompt: str) -> str:
        return await client.chat.completions.create(...)

    # Pattern 2: Direct breaker usage
    breaker = get_circuit_breaker("anthropic", fail_max=5, reset_timeout=30)
    result = await breaker.call_async(anthropic_client.messages.create, ...)
"""
from functools import wraps
from typing import Any, Callable, Dict, List, Optional, Type

from aiobreaker import CircuitBreaker, CircuitBreakerListener, CircuitBreakerState
from prometheus_client import Gauge

from config.logging import get_logger


logger = get_logger(__name__)


# =============================================================================
# Re-export CircuitBreakerError for convenience
# =============================================================================

from aiobreaker import CircuitBreakerError  # noqa: E402, F401


# =============================================================================
# Prometheus Metrics
# =============================================================================

circuit_breaker_state_gauge = Gauge(
    "circuit_breaker_state",
    "Circuit breaker state (0=closed, 1=open, 2=half_open)",
    ["service"]
)


# =============================================================================
# Custom Listener for Observability
# =============================================================================

class CircuitBreakerMetricsListener(CircuitBreakerListener):
    """
    Listener that emits Prometheus metrics and structured logs.
    """

    def __init__(self, service_name: str):
        self.service_name = service_name

    def state_change(self, cb: CircuitBreaker, old_state: CircuitBreakerState, new_state: CircuitBreakerState) -> None:
        """Handle state changes."""
        # Map state to numeric value for Prometheus
        state_values = {
            CircuitBreakerState.CLOSED: 0,
            CircuitBreakerState.OPEN: 1,
            CircuitBreakerState.HALF_OPEN: 2,
        }

        circuit_breaker_state_gauge.labels(service=self.service_name).set(
            state_values.get(new_state, 0)
        )

        logger.warning(
            "circuit_breaker_state_change",
            service=self.service_name,
            old_state=old_state.name,
            new_state=new_state.name,
        )

    def failure(self, cb: CircuitBreaker, exc: Exception) -> None:
        """Handle failure events."""
        logger.warning(
            "circuit_breaker_failure",
            service=self.service_name,
            error=str(exc),
            error_type=type(exc).__name__,
            fail_counter=cb.fail_counter,
            state=cb.state.name,
        )

    def success(self, cb: CircuitBreaker) -> None:
        """Handle success events (useful for debugging)."""
        pass  # Don't log every success


# =============================================================================
# Circuit Breaker Registry
# =============================================================================

_breakers: Dict[str, CircuitBreaker] = {}


def get_circuit_breaker(
    service_name: str,
    fail_max: int = 5,
    reset_timeout: float = 30.0,
    exclude: Optional[List[Type[Exception]]] = None,
) -> CircuitBreaker:
    """
    Get or create a circuit breaker for a service.

    Args:
        service_name: Unique name for the service (used in metrics)
        fail_max: Number of consecutive failures before opening
        reset_timeout: Seconds before testing recovery
        exclude: Exception types that should NOT count as failures

    Returns:
        CircuitBreaker instance

    Example:
        breaker = get_circuit_breaker("openai", fail_max=3, reset_timeout=60)
        result = await breaker.call_async(my_func, arg1, arg2)
    """
    if service_name not in _breakers:
        listener = CircuitBreakerMetricsListener(service_name)
        breaker = CircuitBreaker(
            fail_max=fail_max,
            reset_timeout=reset_timeout,
            exclude=exclude or [],
            listeners=[listener],
        )
        _breakers[service_name] = breaker

        # Initialize Prometheus metric
        circuit_breaker_state_gauge.labels(service=service_name).set(0)

        logger.info(
            "circuit_breaker_created",
            service=service_name,
            fail_max=fail_max,
            reset_timeout=reset_timeout,
        )

    return _breakers[service_name]


# =============================================================================
# Decorator
# =============================================================================

def circuit_breaker(
    service_name: str,
    fail_max: int = 5,
    reset_timeout: float = 30.0,
    exclude: Optional[List[Type[Exception]]] = None,
) -> Callable:
    """
    Decorator to wrap an async function with a circuit breaker.

    Args:
        service_name: Unique name for the service
        fail_max: Number of consecutive failures before opening
        reset_timeout: Seconds before testing recovery
        exclude: Exception types that should NOT count as failures

    Returns:
        Decorator function

    Example:
        @circuit_breaker("openai", fail_max=3, reset_timeout=60)
        async def call_openai(prompt: str) -> str:
            return await client.chat.completions.create(...)

        # Access the breaker for inspection
        print(call_openai.circuit_breaker.state)
    """
    def decorator(func: Callable) -> Callable:
        breaker = get_circuit_breaker(
            service_name=service_name,
            fail_max=fail_max,
            reset_timeout=reset_timeout,
            exclude=exclude,
        )

        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            return await breaker.call_async(func, *args, **kwargs)

        # Attach breaker for external access
        wrapper.circuit_breaker = breaker
        return wrapper

    return decorator


# =============================================================================
# Utility Functions
# =============================================================================

def get_all_breakers() -> Dict[str, CircuitBreaker]:
    """Get all registered circuit breakers."""
    return _breakers.copy()


def reset_breaker(service_name: str) -> bool:
    """
    Reset a circuit breaker to closed state.

    Args:
        service_name: Name of the service

    Returns:
        True if reset, False if not found
    """
    if service_name in _breakers:
        breaker = _breakers[service_name]
        # Force close by resetting counters
        breaker._fail_counter = 0
        breaker._state = CircuitBreakerState.CLOSED
        circuit_breaker_state_gauge.labels(service=service_name).set(0)
        logger.info("circuit_breaker_reset", service=service_name)
        return True
    return False
