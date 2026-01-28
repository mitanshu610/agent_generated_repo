"""Temporal constants.

Central place for Temporal task queue names, namespaces, and health check paths.
"""

from __future__ import annotations

# Default namespace used by Temporal server
TEMPORAL_NAMESPACE_DEFAULT = "default"

# Default task queue used when one isn't explicitly specified
TASK_QUEUE_DEFAULT = "default"

# Health check file paths (commonly used with k8s exec/file probes)
HEALTH_CHECK_FILENAME = "/tmp/healthz"
READY_CHECK_FILENAME = "/tmp/readyz"

# Health check intervals (seconds)
HEALTH_CHECK_CONSUMER_TIME = 30
READY_CHECK_CONSUMER_TIME = 30

HEALTH_CHECK_LOG_INFO_MESSAGE = "Health check file updated"
READY_CHECK_LOG_INFO_MESSAGE = "Ready check file updated"
