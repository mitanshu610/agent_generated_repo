"""Application entry point.

This file handles starting the application server or specific Temporal workers
based on the configuration mode.
"""

import sys
import os
import asyncio
from config.settings import loaded_config
from logger.config import logger

# [Module Workers] - Do not remove this line, used for automatic registration
# The Custom Modules Agent will inject module worker imports here
try:
    import authcore.temporal.worker
except ImportError:
    pass


if __name__ == "__main__":
    mode = loaded_config.mode.lower()
    
    # 1. Start Server
    if mode == "server":
        from app.main import main as server_main
        server_main()
        
    # 2. Start Worker
    else:
        from utils.temporal.worker_registry import list_worker_names
        from utils.temporal.health import run_worker
        
        # Check if mode corresponds to a valid worker queue
        worker_queues = list_worker_names()
        
        if mode in worker_queues:
            try:
                logger.info(f"Starting Temporal Worker: {mode}")
                asyncio.run(run_worker(mode))
            except Exception as e:
                logger.error(f"ENTRYPOINT: Error starting worker {mode}: {e}")
                sys.exit(1)
        else:
            available_workers = ", ".join(worker_queues)
            logger.error(f"ENTRYPOINT: Unknown mode '{mode}'")
            logger.error(f"Available modes: server, {available_workers}")
            sys.exit(1)
