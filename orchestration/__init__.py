# =============================================================================
# Orchestration package
# =============================================================================
"""
Trading orchestration module.

Provides the complete trading workflow coordination including:
- Master Orchestrator: Coordinates all agent teams
- Trading Sessions: Tracks analysis and trading workflows
- Temporal Workflows: Durable workflow execution
"""
from orchestration.master_orchestrator import MasterOrchestrator

__all__ = ["MasterOrchestrator"]
