# =============================================================================
# agents/manager/manager_agent.py
# =============================================================================
"""
Manager Agent.

Final authorization for trading proposals.
Reviews proposals against portfolio limits and risk parameters.
"""
from typing import Any, Dict, List, Optional
from dataclasses import dataclass

from langchain_core.messages import HumanMessage, SystemMessage

from agents.base import BaseAgent, AgentOutput, AgentRole, AgentSignal
from agents.llm_factory import create_llm
from config.logging import get_logger


logger = get_logger(__name__)


SYSTEM_PROMPT = """You are the Portfolio Manager with final authorization authority.

Your role is to review trading proposals and make the final decision:

1. Review the trading proposal
2. Check against portfolio limits
3. Consider overall portfolio risk
4. Approve, reject, or modify the proposal

Decision criteria:
- Position size within limits
- Portfolio concentration acceptable
- Risk/reward ratio adequate (minimum 1.5:1)
- Conviction level appropriate for size
- No excessive correlation with existing positions

Your decision MUST be one of:
- APPROVED: Execute as proposed
- APPROVED_MODIFIED: Execute with modifications (specify changes)
- REJECTED: Do not execute (specify reason)

Be decisive but prudent. Your job is to protect the portfolio while allowing good trades.
"""


@dataclass
class AuthorizationDecision:
    """Authorization decision for a trade."""
    status: str  # APPROVED, APPROVED_MODIFIED, REJECTED
    original_proposal: Dict[str, Any]
    modified_proposal: Optional[Dict[str, Any]] = None
    reason: str = ""
    risk_notes: List[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "original_proposal": self.original_proposal,
            "modified_proposal": self.modified_proposal,
            "reason": self.reason,
            "risk_notes": self.risk_notes or [],
        }


class ManagerAgent(BaseAgent):
    """
    Manager agent for final trade authorization.
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
        max_position_percent: float = 0.10,
        max_sector_percent: float = 0.30,
        min_risk_reward: float = 1.5,
    ):
        super().__init__(
            name="manager",
            role=AgentRole.MANAGER,
            model_provider=model_provider,
            model_name=model_name,
        )
        self.max_position_percent = max_position_percent
        self.max_sector_percent = max_sector_percent
        self.min_risk_reward = min_risk_reward

    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT

    def get_tools(self) -> list:
        return []

    async def run(
        self,
        input_data: Dict[str, Any],
        **kwargs,
    ) -> AgentOutput:
        """Run authorization check."""
        return await self.authorize(input_data)

    async def authorize(
        self,
        authorization_request: Dict[str, Any],
    ) -> AgentOutput:
        """
        Authorize a trading proposal.

        Args:
            authorization_request: Contains proposal and portfolio state

        Returns:
            AgentOutput with authorization decision
        """
        from utils.agent_tracking import track_agent_run

        proposal = authorization_request.get("proposal", {})
        portfolio = authorization_request.get("portfolio", {})
        symbol = proposal.get("symbol", "UNKNOWN")
        request_id = authorization_request.get("request_id")

        async with track_agent_run(
            agent_name=self.full_name,
            request_id=request_id,
            model=self.model_name,
            provider=self.model_provider,
        ) as tracker:
            try:
                # First do rule-based checks
                rule_checks = self._check_rules(proposal, portfolio)

                llm = create_llm(
                    provider=self.model_provider,
                    model=self.model_name,
                )

                user_message = f"""
Review this trading proposal for final authorization:

=== PROPOSAL ===
Symbol: {symbol}
Action: {proposal.get('action', 'N/A')}
Entry Price: ${proposal.get('entry_price', 0):.2f}
Shares: {proposal.get('shares', 0)}
Stop Loss: ${proposal.get('stop_loss', 0):.2f}
Target Price: ${proposal.get('target_price', 0):.2f}
Timeframe: {proposal.get('timeframe', 'N/A')}
Conviction: {proposal.get('conviction', 'N/A')}
Risk/Reward: {proposal.get('risk_reward_ratio', 0):.2f}:1
Rationale: {proposal.get('rationale', 'N/A')}

=== PORTFOLIO STATE ===
Total Value: ${portfolio.get('value', 100000):,.2f}
Cash Available: ${portfolio.get('cash', 50000):,.2f}
Current Positions: {len(portfolio.get('positions', {}))}

=== RULE-BASED CHECKS ===
{self._format_rule_checks(rule_checks)}

=== LIMITS ===
Max Position Size: {self.max_position_percent*100}%
Max Sector Exposure: {self.max_sector_percent*100}%
Min Risk/Reward: {self.min_risk_reward}:1

Make your authorization decision. You MUST include:
DECISION: [APPROVED / APPROVED_MODIFIED / REJECTED]
REASON: [Your reasoning]
MODIFICATIONS: [If modified, specify changes]
RISK_NOTES: [Any risk observations]
"""

                messages = [
                    SystemMessage(content=self.get_system_prompt()),
                    HumanMessage(content=user_message),
                ]

                response = await llm.ainvoke(messages)
                tracker.record_result(response)

                decision_text = response.content

                # Parse the decision
                decision = self._parse_decision(proposal, decision_text, rule_checks)

                # Determine signal
                signal = AgentSignal.HOLD
                if decision.status == "APPROVED":
                    signal = AgentSignal.BUY if proposal.get("action") == "BUY" else AgentSignal.SELL
                elif decision.status == "APPROVED_MODIFIED":
                    signal = AgentSignal.BUY if proposal.get("action") == "BUY" else AgentSignal.SELL

                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=signal,
                    confidence=0.95 if decision.status == "APPROVED" else 0.7 if decision.status == "APPROVED_MODIFIED" else 0.3,
                    analysis=decision_text,
                    reasoning=decision.reason,
                    data={
                        "decision": decision.to_dict(),
                        "symbol": symbol,
                        "authorized": decision.status != "REJECTED",
                    },
                    metadata={
                        "request_id": request_id,
                    },
                )

            except Exception as e:
                logger.error(
                    "authorization_failed",
                    symbol=symbol,
                    error=str(e),
                )

                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=AgentSignal.HOLD,
                    confidence=0.0,
                    analysis=f"Authorization failed: {str(e)}",
                    reasoning="Error during authorization",
                    data={
                        "authorized": False,
                        "error": str(e),
                    },
                )

    def _check_rules(
        self,
        proposal: Dict[str, Any],
        portfolio: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Perform rule-based checks on the proposal."""
        checks = {
            "passed": True,
            "issues": [],
            "warnings": [],
        }

        portfolio_value = portfolio.get("value", 100000)
        cash = portfolio.get("cash", 50000)
        entry_price = proposal.get("entry_price", 0)
        shares = proposal.get("shares", 0)
        stop_loss = proposal.get("stop_loss", 0)
        target_price = proposal.get("target_price", 0)

        # Calculate position value
        position_value = entry_price * shares
        position_percent = position_value / portfolio_value if portfolio_value > 0 else 0

        # Check 1: Position size
        if position_percent > self.max_position_percent:
            checks["issues"].append(
                f"Position size {position_percent*100:.1f}% exceeds limit {self.max_position_percent*100}%"
            )
            checks["passed"] = False

        # Check 2: Cash available
        if position_value > cash:
            checks["issues"].append(
                f"Position value ${position_value:,.2f} exceeds available cash ${cash:,.2f}"
            )
            checks["passed"] = False

        # Check 3: Risk/reward ratio
        if entry_price > 0 and stop_loss > 0 and target_price > 0:
            risk = entry_price - stop_loss
            reward = target_price - entry_price
            rr_ratio = reward / risk if risk > 0 else 0

            if rr_ratio < self.min_risk_reward:
                checks["warnings"].append(
                    f"Risk/reward {rr_ratio:.2f}:1 below minimum {self.min_risk_reward}:1"
                )

        # Check 4: Stop loss sanity
        if proposal.get("action") == "BUY" and stop_loss >= entry_price:
            checks["issues"].append("Stop loss must be below entry price for long positions")
            checks["passed"] = False

        # Check 5: Target sanity
        if proposal.get("action") == "BUY" and target_price <= entry_price:
            checks["warnings"].append("Target price should be above entry for long positions")

        return checks

    def _format_rule_checks(self, checks: Dict[str, Any]) -> str:
        """Format rule checks for the prompt."""
        lines = []

        if checks["passed"]:
            lines.append("All rule-based checks PASSED")
        else:
            lines.append("Rule-based checks FAILED")

        for issue in checks["issues"]:
            lines.append(f"  - ISSUE: {issue}")

        for warning in checks["warnings"]:
            lines.append(f"  - WARNING: {warning}")

        return "\n".join(lines)

    def _parse_decision(
        self,
        proposal: Dict[str, Any],
        text: str,
        rule_checks: Dict[str, Any],
    ) -> AuthorizationDecision:
        """Parse authorization decision from LLM response."""
        import re

        # Extract decision
        decision_match = re.search(r"DECISION:\s*(APPROVED_MODIFIED|APPROVED|REJECTED)", text, re.IGNORECASE)
        status = decision_match.group(1).upper() if decision_match else "REJECTED"

        # If rules failed and LLM approved, override to modified
        if not rule_checks["passed"] and status == "APPROVED":
            status = "APPROVED_MODIFIED"

        # Extract reason
        reason_match = re.search(r"REASON:\s*([^\n]+(?:\n(?!MODIFICATIONS|RISK)[^\n]+)*)", text, re.IGNORECASE)
        reason = reason_match.group(1).strip() if reason_match else "No reason provided"

        # Extract modifications if any
        modifications = None
        if status == "APPROVED_MODIFIED":
            mod_match = re.search(r"MODIFICATIONS:\s*([^\n]+(?:\n(?!RISK)[^\n]+)*)", text, re.IGNORECASE)
            if mod_match:
                modifications = proposal.copy()
                # Parse any specific modifications mentioned
                mod_text = mod_match.group(1).lower()
                if "reduce" in mod_text or "fewer" in mod_text:
                    modifications["shares"] = int(proposal.get("shares", 0) * 0.5)

        # Extract risk notes
        risk_match = re.search(r"RISK_NOTES:\s*([^\n]+(?:\n(?!$)[^\n]+)*)", text, re.IGNORECASE)
        risk_notes = [risk_match.group(1).strip()] if risk_match else []

        return AuthorizationDecision(
            status=status,
            original_proposal=proposal,
            modified_proposal=modifications,
            reason=reason,
            risk_notes=risk_notes,
        )
