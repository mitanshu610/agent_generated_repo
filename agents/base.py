# =============================================================================
# agents/base.py
# =============================================================================
"""
Base agent class for all trading agents.

All agents inherit from BaseAgent and implement the required methods.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from langchain_core.tools import BaseTool

from config.logging import get_logger


logger = get_logger(__name__)


# =============================================================================
# Agent Types
# =============================================================================

class AgentRole(str, Enum):
    """Agent roles in the trading system."""
    ANALYST = "analyst"
    RESEARCHER = "researcher"
    RISK_MANAGER = "risk_manager"
    TRADER = "trader"
    MANAGER = "manager"
    EXECUTOR = "executor"


class AgentSignal(str, Enum):
    """Trading signals agents can produce."""
    STRONG_BUY = "strong_buy"
    BUY = "buy"
    HOLD = "hold"
    SELL = "sell"
    STRONG_SELL = "strong_sell"


# =============================================================================
# Agent Output
# =============================================================================

@dataclass
class AgentOutput:
    """
    Standardized output from any agent.

    Attributes:
        agent_name: Name of the agent
        role: Agent's role
        signal: Trading signal (if applicable)
        confidence: Confidence score (0-1)
        analysis: Main analysis text
        reasoning: Reasoning behind the analysis
        data: Structured data output
        metadata: Additional metadata
    """
    agent_name: str
    role: AgentRole
    signal: Optional[AgentSignal] = None
    confidence: float = 0.0
    analysis: str = ""
    reasoning: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "agent_name": self.agent_name,
            "role": self.role.value,
            "signal": self.signal.value if self.signal else None,
            "confidence": self.confidence,
            "analysis": self.analysis,
            "reasoning": self.reasoning,
            "data": self.data,
            "metadata": self.metadata,
        }

    @property
    def is_bullish(self) -> bool:
        """Check if signal is bullish."""
        return self.signal in (AgentSignal.STRONG_BUY, AgentSignal.BUY)

    @property
    def is_bearish(self) -> bool:
        """Check if signal is bearish."""
        return self.signal in (AgentSignal.STRONG_SELL, AgentSignal.SELL)


# =============================================================================
# Base Agent
# =============================================================================

class BaseAgent(ABC):
    """
    Abstract base class for all trading agents.

    All agent implementations must inherit from this class
    and implement the required abstract methods.
    """

    def __init__(
        self,
        name: str,
        role: AgentRole,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        """
        Initialize agent.

        Args:
            name: Unique agent name
            role: Agent's role in the system
            model_provider: LLM provider (openai, anthropic)
            model_name: Specific model name (uses default if None)
        """
        self.name = name
        self.role = role
        self.model_provider = model_provider
        self.model_name = model_name
        self._llm = None
        self._agent = None

    @property
    def full_name(self) -> str:
        """Get full agent name with role."""
        return f"{self.role.value}.{self.name}"

    @abstractmethod
    def get_system_prompt(self) -> str:
        """
        Get the system prompt for this agent.

        Returns:
            System prompt string
        """
        pass

    @abstractmethod
    def get_tools(self) -> List[BaseTool]:
        """
        Get the tools available to this agent.

        Returns:
            List of LangChain tools
        """
        pass

    @abstractmethod
    async def run(
        self,
        input_data: Dict[str, Any],
        **kwargs,
    ) -> AgentOutput:
        """
        Run the agent with input data.

        Args:
            input_data: Input data for the agent
            **kwargs: Additional parameters

        Returns:
            AgentOutput with analysis results
        """
        pass

    def _create_llm(self):
        """Create LLM instance for this agent."""
        from agents.llm_factory import create_llm

        if self._llm is None:
            self._llm = create_llm(
                provider=self.model_provider,
                model=self.model_name,
            )
        return self._llm

    async def _invoke_with_tracking(
        self,
        messages: List[Dict[str, str]],
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Invoke LLM with token tracking.

        Args:
            messages: List of message dicts
            request_id: Request ID for tracking

        Returns:
            LLM response
        """
        from utils.agent_tracking import track_agent_run

        async with track_agent_run(
            agent_name=self.full_name,
            request_id=request_id,
            model=self.model_name,
            provider=self.model_provider,
        ) as tracker:
            llm = self._create_llm()
            result = await llm.ainvoke(messages)
            tracker.record_result(result)

        return result

    def _parse_signal(self, text: str) -> Optional[AgentSignal]:
        """
        Parse a trading signal from text.

        Args:
            text: Text containing signal

        Returns:
            AgentSignal or None
        """
        text_lower = text.lower()

        if "strong buy" in text_lower or "strongly bullish" in text_lower:
            return AgentSignal.STRONG_BUY
        elif "strong sell" in text_lower or "strongly bearish" in text_lower:
            return AgentSignal.STRONG_SELL
        elif "buy" in text_lower or "bullish" in text_lower:
            return AgentSignal.BUY
        elif "sell" in text_lower or "bearish" in text_lower:
            return AgentSignal.SELL
        elif "hold" in text_lower or "neutral" in text_lower:
            return AgentSignal.HOLD

        return None

    def _parse_confidence(self, text: str) -> float:
        """
        Parse confidence score from text.

        Args:
            text: Text containing confidence

        Returns:
            Confidence score (0-1)
        """
        import re

        # Look for percentage patterns
        match = re.search(r'(\d{1,3})%', text)
        if match:
            return min(1.0, int(match.group(1)) / 100)

        # Look for decimal patterns
        match = re.search(r'confidence[:\s]+(\d*\.?\d+)', text.lower())
        if match:
            value = float(match.group(1))
            return min(1.0, value if value <= 1 else value / 100)

        # Default moderate confidence
        return 0.5


# =============================================================================
# Analysis Agent Base
# =============================================================================

class AnalysisAgent(BaseAgent):
    """Base class for analysis agents (fundamentals, technical, etc.)."""

    def __init__(
        self,
        name: str,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name=name,
            role=AgentRole.ANALYST,
            model_provider=model_provider,
            model_name=model_name,
        )

    @abstractmethod
    async def analyze(
        self,
        symbol: str,
        data: Dict[str, Any],
    ) -> AgentOutput:
        """
        Analyze data for a symbol.

        Args:
            symbol: Stock symbol
            data: Data to analyze

        Returns:
            Analysis results
        """
        pass

    async def run(
        self,
        input_data: Dict[str, Any],
        **kwargs,
    ) -> AgentOutput:
        """Run analysis on input data."""
        symbol = input_data.get("symbol", "")
        return await self.analyze(symbol, input_data)


# =============================================================================
# Research Agent Base
# =============================================================================

class ResearchAgent(BaseAgent):
    """Base class for research agents (bull/bear researchers)."""

    def __init__(
        self,
        name: str,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name=name,
            role=AgentRole.RESEARCHER,
            model_provider=model_provider,
            model_name=model_name,
        )

    @abstractmethod
    async def research(
        self,
        symbol: str,
        analyst_outputs: List[AgentOutput],
    ) -> AgentOutput:
        """
        Conduct research based on analyst outputs.

        Args:
            symbol: Stock symbol
            analyst_outputs: Outputs from analyst agents

        Returns:
            Research findings
        """
        pass

    async def run(
        self,
        input_data: Dict[str, Any],
        **kwargs,
    ) -> AgentOutput:
        """Run research on input data."""
        symbol = input_data.get("symbol", "")
        analyst_outputs = input_data.get("analyst_outputs", [])
        return await self.research(symbol, analyst_outputs)


# =============================================================================
# Risk Agent Base
# =============================================================================

class RiskAgent(BaseAgent):
    """Base class for risk management agents."""

    def __init__(
        self,
        name: str,
        risk_profile: str,  # aggressive, neutral, conservative
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name=name,
            role=AgentRole.RISK_MANAGER,
            model_provider=model_provider,
            model_name=model_name,
        )
        self.risk_profile = risk_profile

    @abstractmethod
    async def assess_risk(
        self,
        symbol: str,
        proposal: Dict[str, Any],
        portfolio: Dict[str, Any],
    ) -> AgentOutput:
        """
        Assess risk of a trading proposal.

        Args:
            symbol: Stock symbol
            proposal: Trading proposal
            portfolio: Current portfolio state

        Returns:
            Risk assessment
        """
        pass

    async def run(
        self,
        input_data: Dict[str, Any],
        **kwargs,
    ) -> AgentOutput:
        """Run risk assessment."""
        symbol = input_data.get("symbol", "")
        proposal = input_data.get("proposal", {})
        portfolio = input_data.get("portfolio", {})
        return await self.assess_risk(symbol, proposal, portfolio)
