# =============================================================================
# agents/execution/paper_broker.py
# =============================================================================
"""
Paper Broker for simulated trade execution.

Manages a paper trading portfolio with simulated fills.
"""
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from enum import Enum

from config.logging import get_logger


logger = get_logger(__name__)


class OrderStatus(str, Enum):
    """Order status enumeration."""
    PENDING = "pending"
    FILLED = "filled"
    PARTIALLY_FILLED = "partially_filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class OrderSide(str, Enum):
    """Order side enumeration."""
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    """Order type enumeration."""
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"
    STOP_LIMIT = "stop_limit"


@dataclass
class Order:
    """Represents a trading order."""
    id: str
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: int
    limit_price: Optional[float] = None
    stop_price: Optional[float] = None
    status: OrderStatus = OrderStatus.PENDING
    filled_quantity: int = 0
    filled_price: float = 0.0
    created_at: int = field(default_factory=lambda: int(time.time()))
    filled_at: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "symbol": self.symbol,
            "side": self.side.value,
            "order_type": self.order_type.value,
            "quantity": self.quantity,
            "limit_price": self.limit_price,
            "stop_price": self.stop_price,
            "status": self.status.value,
            "filled_quantity": self.filled_quantity,
            "filled_price": self.filled_price,
            "created_at": self.created_at,
            "filled_at": self.filled_at,
            "metadata": self.metadata,
        }


@dataclass
class Position:
    """Represents a portfolio position."""
    symbol: str
    quantity: int
    average_cost: float
    current_price: float = 0.0
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0

    @property
    def market_value(self) -> float:
        return self.quantity * self.current_price

    @property
    def cost_basis(self) -> float:
        return self.quantity * self.average_cost

    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "quantity": self.quantity,
            "average_cost": self.average_cost,
            "current_price": self.current_price,
            "market_value": self.market_value,
            "cost_basis": self.cost_basis,
            "unrealized_pnl": self.unrealized_pnl,
            "realized_pnl": self.realized_pnl,
        }


class PaperBroker:
    """
    Paper trading broker for simulated execution.

    Tracks positions, orders, and portfolio value without real money.
    """

    def __init__(
        self,
        initial_cash: float = 100000.0,
        slippage_percent: float = 0.001,  # 0.1% slippage
        commission_per_share: float = 0.0,  # No commission
    ):
        """
        Initialize paper broker.

        Args:
            initial_cash: Starting cash balance
            slippage_percent: Simulated slippage percentage
            commission_per_share: Commission per share
        """
        self.initial_cash = initial_cash
        self.cash = initial_cash
        self.slippage_percent = slippage_percent
        self.commission_per_share = commission_per_share

        self.positions: Dict[str, Position] = {}
        self.orders: Dict[str, Order] = {}
        self.order_history: List[Order] = []
        self.trade_history: List[Dict[str, Any]] = []

    async def submit_order(
        self,
        symbol: str,
        side: str,
        quantity: int,
        order_type: str = "market",
        limit_price: Optional[float] = None,
        stop_price: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Order:
        """
        Submit a new order.

        Args:
            symbol: Stock symbol
            side: "buy" or "sell"
            quantity: Number of shares
            order_type: "market", "limit", "stop", "stop_limit"
            limit_price: Limit price for limit orders
            stop_price: Stop price for stop orders
            metadata: Additional order metadata

        Returns:
            Created Order object
        """
        order = Order(
            id=str(uuid.uuid4())[:8],
            symbol=symbol.upper(),
            side=OrderSide(side.lower()),
            order_type=OrderType(order_type.lower()),
            quantity=quantity,
            limit_price=limit_price,
            stop_price=stop_price,
            metadata=metadata or {},
        )

        self.orders[order.id] = order

        logger.info(
            "order_submitted",
            order_id=order.id,
            symbol=symbol,
            side=side,
            quantity=quantity,
            order_type=order_type,
        )

        # For market orders, execute immediately
        if order.order_type == OrderType.MARKET:
            await self._execute_market_order(order)

        return order

    async def _execute_market_order(self, order: Order) -> None:
        """Execute a market order with simulated fill."""
        # Get current price
        current_price = await self._get_current_price(order.symbol)

        if current_price is None:
            order.status = OrderStatus.REJECTED
            logger.warning(
                "order_rejected",
                order_id=order.id,
                reason="unable_to_get_price",
            )
            return

        # Apply slippage
        if order.side == OrderSide.BUY:
            fill_price = current_price * (1 + self.slippage_percent)
        else:
            fill_price = current_price * (1 - self.slippage_percent)

        # Calculate order value
        order_value = fill_price * order.quantity
        commission = self.commission_per_share * order.quantity

        # Check if we have enough cash for buy
        if order.side == OrderSide.BUY:
            total_cost = order_value + commission
            if total_cost > self.cash:
                order.status = OrderStatus.REJECTED
                logger.warning(
                    "order_rejected",
                    order_id=order.id,
                    reason="insufficient_funds",
                    required=total_cost,
                    available=self.cash,
                )
                return

        # Check if we have enough shares for sell
        if order.side == OrderSide.SELL:
            position = self.positions.get(order.symbol)
            if not position or position.quantity < order.quantity:
                order.status = OrderStatus.REJECTED
                logger.warning(
                    "order_rejected",
                    order_id=order.id,
                    reason="insufficient_shares",
                )
                return

        # Execute the order
        await self._fill_order(order, fill_price, commission)

    async def _fill_order(
        self,
        order: Order,
        fill_price: float,
        commission: float,
    ) -> None:
        """Fill an order and update positions."""
        order.status = OrderStatus.FILLED
        order.filled_quantity = order.quantity
        order.filled_price = fill_price
        order.filled_at = int(time.time())

        if order.side == OrderSide.BUY:
            # Deduct cash
            total_cost = (fill_price * order.quantity) + commission
            self.cash -= total_cost

            # Update or create position
            if order.symbol in self.positions:
                pos = self.positions[order.symbol]
                total_shares = pos.quantity + order.quantity
                total_cost_basis = (pos.quantity * pos.average_cost) + (order.quantity * fill_price)
                pos.quantity = total_shares
                pos.average_cost = total_cost_basis / total_shares
            else:
                self.positions[order.symbol] = Position(
                    symbol=order.symbol,
                    quantity=order.quantity,
                    average_cost=fill_price,
                    current_price=fill_price,
                )

        elif order.side == OrderSide.SELL:
            pos = self.positions[order.symbol]
            proceeds = (fill_price * order.quantity) - commission
            realized_pnl = (fill_price - pos.average_cost) * order.quantity

            # Add cash
            self.cash += proceeds

            # Update position
            pos.quantity -= order.quantity
            pos.realized_pnl += realized_pnl

            # Remove position if fully closed
            if pos.quantity <= 0:
                del self.positions[order.symbol]

        # Record trade
        trade = {
            "order_id": order.id,
            "symbol": order.symbol,
            "side": order.side.value,
            "quantity": order.quantity,
            "price": fill_price,
            "commission": commission,
            "timestamp": order.filled_at,
        }
        self.trade_history.append(trade)
        self.order_history.append(order)

        logger.info(
            "order_filled",
            order_id=order.id,
            symbol=order.symbol,
            side=order.side.value,
            quantity=order.quantity,
            price=fill_price,
        )

    async def _get_current_price(self, symbol: str) -> Optional[float]:
        """Get current price for a symbol."""
        from data_sources.market.yahoo_finance import YahooFinanceDataSource

        try:
            source = YahooFinanceDataSource()
            await source.initialize()
            return await source.get_current_price(symbol)
        except Exception as e:
            logger.error("price_fetch_failed", symbol=symbol, error=str(e))
            return None

    async def get_portfolio_value(self) -> Dict[str, Any]:
        """Get current portfolio value and positions."""
        # Update position prices
        total_positions_value = 0.0
        for symbol, pos in self.positions.items():
            price = await self._get_current_price(symbol)
            if price:
                pos.current_price = price
                pos.unrealized_pnl = (price - pos.average_cost) * pos.quantity
            total_positions_value += pos.market_value

        total_value = self.cash + total_positions_value

        return {
            "cash": round(self.cash, 2),
            "positions_value": round(total_positions_value, 2),
            "total_value": round(total_value, 2),
            "initial_value": self.initial_cash,
            "total_return": round((total_value - self.initial_cash) / self.initial_cash * 100, 2),
            "positions": {s: p.to_dict() for s, p in self.positions.items()},
        }

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel a pending order."""
        if order_id in self.orders:
            order = self.orders[order_id]
            if order.status == OrderStatus.PENDING:
                order.status = OrderStatus.CANCELLED
                logger.info("order_cancelled", order_id=order_id)
                return True
        return False

    def get_position(self, symbol: str) -> Optional[Position]:
        """Get position for a symbol."""
        return self.positions.get(symbol.upper())

    def get_order(self, order_id: str) -> Optional[Order]:
        """Get order by ID."""
        return self.orders.get(order_id)
