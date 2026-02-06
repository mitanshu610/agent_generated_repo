# =============================================================================
# utils/temporal/constants.py
# =============================================================================
"""
Global Temporal constants.
"""

# Health check file paths (for K8s probes)
HEALTH_CHECK_FILENAME = "/tmp/healthz"
READY_CHECK_FILENAME = "/tmp/readyz"

# Health check intervals (seconds)
HEALTH_CHECK_CONSUMER_TIME = 10
READY_CHECK_CONSUMER_TIME = 10

# Log messages
HEALTH_CHECK_LOG_INFO_MESSAGE = "Health check passed"
READY_CHECK_LOG_INFO_MESSAGE = "Ready check passed"

# Default timeouts
DEFAULT_WORKFLOW_EXECUTION_TIMEOUT_HOURS = 24
DEFAULT_ACTIVITY_START_TO_CLOSE_TIMEOUT_SECONDS = 300
DEFAULT_ACTIVITY_RETRY_INITIAL_INTERVAL_SECONDS = 10
DEFAULT_ACTIVITY_RETRY_MAX_INTERVAL_SECONDS = 300
DEFAULT_ACTIVITY_MAX_ATTEMPTS = 3
