# =============================================================================
# agents/execution/execution_agent.py
# =============================================================================
"""
Execution Agent.

Handles order submission and execution through the paper broker.
"""
from typing import Any, Dict, List, Optional

from agents.base import BaseAgent, AgentOutput, AgentRole, AgentSignal
from agents.execution.paper_broker import PaperBroker, Order
from config.logging import get_logger


logger = get_logger(__name__)


class ExecutionAgent(BaseAgent):
    """
    Execution agent for order management.

    Handles:
    - Order submission to paper broker
    - Execution monitoring
    - Status reporting
    """

    def __init__(
        self,
        broker: Optional[PaperBroker] = None,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name="executor",
            role=AgentRole.EXECUTOR,
            model_provider=model_provider,
            model_name=model_name,
        )
        self.broker = broker or PaperBroker()

    def get_system_prompt(self) -> str:
        return "You are the Execution Agent responsible for order execution."

    def get_tools(self) -> list:
        return []

    async def run(
        self,
        input_data: Dict[str, Any],
        **kwargs,
    ) -> AgentOutput:
        """Execute the authorized trade."""
        return await self.execute(input_data)

    async def execute(
        self,
        execution_request: Dict[str, Any],
    ) -> AgentOutput:
        """
        Execute an authorized trade.

        Args:
            execution_request: Contains authorization decision and execution parameters

        Returns:
            AgentOutput with execution results
        """
        from utils.agent_tracking import track_agent_run

        authorization = execution_request.get("authorization", {})
        decision = authorization.get("decision", {})
        request_id = execution_request.get("request_id")

        # Get the proposal (use modified if available)
        proposal = decision.get("modified_proposal") or decision.get("original_proposal", {})
        symbol = proposal.get("symbol", "UNKNOWN")
        action = proposal.get("action", "HOLD")

        async with track_agent_run(
            agent_name=self.full_name,
            request_id=request_id,
            model=self.model_name,
            provider=self.model_provider,
        ) as tracker:
            # Check if authorized
            if decision.get("status") == "REJECTED":
                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=AgentSignal.HOLD,
                    confidence=1.0,
                    analysis="Trade was not authorized. No execution performed.",
                    reasoning="Authorization was rejected.",
                    data={
                        "executed": False,
                        "reason": "rejected",
                        "symbol": symbol,
                    },
                )

            if action == "HOLD":
                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=AgentSignal.HOLD,
                    confidence=1.0,
                    analysis="HOLD action - no trade to execute.",
                    reasoning="Proposal action is HOLD.",
                    data={
                        "executed": False,
                        "reason": "hold_action",
                        "symbol": symbol,
                    },
                )

            try:
                # Determine order parameters
                side = "buy" if action == "BUY" else "sell"
                quantity = proposal.get("shares", 0)
                entry_price = proposal.get("entry_price", 0)
                stop_loss = proposal.get("stop_loss", 0)

                if quantity <= 0:
                    return AgentOutput(
                        agent_name=self.full_name,
                        role=self.role,
                        signal=AgentSignal.HOLD,
                        confidence=1.0,
                        analysis="Invalid quantity. No execution performed.",
                        reasoning="Quantity must be positive.",
                        data={
                            "executed": False,
                            "reason": "invalid_quantity",
                            "symbol": symbol,
                        },
                    )

                # Submit the main order
                order = await self.broker.submit_order(
                    symbol=symbol,
                    side=side,
                    quantity=quantity,
                    order_type="market",
                    metadata={
                        "entry_price": entry_price,
                        "stop_loss": stop_loss,
                        "request_id": request_id,
                    },
                )

                # Get portfolio state after execution
                portfolio = await self.broker.get_portfolio_value()

                logger.info(
                    "trade_executed",
                    order_id=order.id,
                    symbol=symbol,
                    side=side,
                    quantity=quantity,
                    status=order.status.value,
                )

                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=AgentSignal.BUY if side == "buy" else AgentSignal.SELL,
                    confidence=1.0,
                    analysis=f"""
Trade Execution Report:

Order Details:
- Order ID: {order.id}
- Symbol: {symbol}
- Side: {side.upper()}
- Quantity: {quantity}
- Status: {order.status.value.upper()}
- Fill Price: ${order.filled_price:.2f}

Portfolio After Trade:
- Cash: ${portfolio['cash']:,.2f}
- Positions Value: ${portfolio['positions_value']:,.2f}
- Total Value: ${portfolio['total_value']:,.2f}
- Return: {portfolio['total_return']:.2f}%
""",
                    reasoning=f"Order {order.status.value} at ${order.filled_price:.2f}",
                    data={
                        "executed": order.status.value == "filled",
                        "order": order.to_dict(),
                        "portfolio": portfolio,
                        "symbol": symbol,
                    },
                    metadata={
                        "request_id": request_id,
                    },
                )

            except Exception as e:
                logger.error(
                    "execution_failed",
                    symbol=symbol,
                    error=str(e),
                )

                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=AgentSignal.HOLD,
                    confidence=0.0,
                    analysis=f"Execution failed: {str(e)}",
                    reasoning="Error during execution",
                    data={
                        "executed": False,
                        "error": str(e),
                        "symbol": symbol,
                    },
                )

    async def get_portfolio_status(self) -> Dict[str, Any]:
        """Get current portfolio status."""
        return await self.broker.get_portfolio_value()

    async def get_position(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get position for a symbol."""
        position = self.broker.get_position(symbol)
        return position.to_dict() if position else None

    async def get_order_status(self, order_id: str) -> Optional[Dict[str, Any]]:
        """Get order status."""
        order = self.broker.get_order(order_id)
        return order.to_dict() if order else None
