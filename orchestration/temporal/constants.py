# =============================================================================
# orchestration/temporal/constants.py
# =============================================================================
"""
Temporal constants for trading orchestration.
"""

# Task queue names
TRADING_TASK_QUEUE = "trading_task_queue"

# Timeouts (in seconds)
ANALYST_ACTIVITY_TIMEOUT = 300  # 5 minutes
RESEARCHER_ACTIVITY_TIMEOUT = 300  # 5 minutes
RISK_ACTIVITY_TIMEOUT = 120  # 2 minutes
TRADER_ACTIVITY_TIMEOUT = 180  # 3 minutes
MANAGER_ACTIVITY_TIMEOUT = 120  # 2 minutes
EXECUTION_ACTIVITY_TIMEOUT = 60  # 1 minute

# Workflow timeout
TRADING_WORKFLOW_TIMEOUT = 1800  # 30 minutes

# Retry settings
MAX_RETRY_ATTEMPTS = 3
INITIAL_RETRY_INTERVAL_SECONDS = 10
MAX_RETRY_INTERVAL_SECONDS = 300
BACKOFF_COEFFICIENT = 2.0
