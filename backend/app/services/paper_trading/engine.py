"""
Paper trading engine.
Simulates live trading with real market data but no real capital.
Orders are filled at market price with a configurable delay.
"""

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.logging import get_logger
from app.models.orders import Order, OrderSide, OrderStatus, OrderType, Trade
from app.models.portfolio import Portfolio, Position
from app.schemas.orders import OrderCreate
from app.services.risk.manager import RiskManager
from app.websockets.manager import ws_manager

logger = get_logger(__name__)

FILL_DELAY_SECONDS = 0.5   # Simulated fill latency


class PaperTradingEngine:
    """
    Processes order requests for a paper trading portfolio.
    Market orders are filled immediately at the provided price.
    Publishes fill events over WebSocket.
    """

    def __init__(self, db: AsyncSession, portfolio_id: str) -> None:
        self.db = db
        self.portfolio_id = portfolio_id
        self.risk_manager = RiskManager(db, portfolio_id)

    async def submit_order(self, order_req: OrderCreate, current_price: float) -> Order:
        """Submit and immediately fill a paper order."""

        # Risk check before placing
        await self.risk_manager.check_order(order_req, current_price)

        # Create order record
        order = Order(
            portfolio_id=str(order_req.portfolio_id),
            strategy_id=order_req.strategy_id,
            instrument_id="",  # Resolved below
            symbol=order_req.symbol,
            exchange=order_req.exchange,
            order_type=order_req.order_type,
            side=order_req.side,
            product_type=order_req.product_type,
            quantity=order_req.quantity,
            price=order_req.price,
            trigger_price=order_req.trigger_price,
            status=OrderStatus.OPEN,
            placed_at=datetime.now(timezone.utc),
            tag=order_req.tag,
        )
        self.db.add(order)
        await self.db.flush()

        logger.info(
            "Paper order placed",
            order_id=str(order.id),
            symbol=order.symbol,
            side=order.side,
            qty=order.quantity,
        )

        # Simulate fill delay
        await asyncio.sleep(FILL_DELAY_SECONDS)
        await self._fill_order(order, current_price)
        return order

    async def _fill_order(self, order: Order, market_price: float) -> None:
        fill_price = market_price

        # Apply simple slippage for paper trading
        if order.side == OrderSide.BUY:
            fill_price *= 1.0005
        else:
            fill_price *= 0.9995

        commission = fill_price * order.quantity * 0.0003
        stt = fill_price * order.quantity * 0.001 if order.side == OrderSide.SELL else 0.0

        trade = Trade(
            order_id=str(order.id),
            portfolio_id=self.portfolio_id,
            symbol=order.symbol,
            fill_price=fill_price,
            fill_quantity=order.quantity,
            commission=commission,
            stt=stt,
            filled_at=datetime.now(timezone.utc),
        )
        self.db.add(trade)

        order.status = OrderStatus.COMPLETE
        order.filled_quantity = order.quantity
        order.average_price = fill_price
        order.completed_at = datetime.now(timezone.utc)

        await self._update_position(order, fill_price, commission + stt)
        await self.db.flush()

        # Publish fill event to WebSocket
        await ws_manager.broadcast_portfolio(
            self.portfolio_id,
            {
                "event": "order_fill",
                "order_id": str(order.id),
                "symbol": order.symbol,
                "side": order.side,
                "quantity": order.quantity,
                "fill_price": fill_price,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

        logger.info(
            "Paper order filled",
            symbol=order.symbol,
            side=order.side,
            qty=order.quantity,
            fill_price=fill_price,
        )

    async def _update_position(self, order: Order, fill_price: float, total_cost: float) -> None:
        """Update position and portfolio cash after a fill."""
        stmt = select(Position).where(
            Position.portfolio_id == self.portfolio_id,
            Position.symbol == order.symbol,
            Position.is_open == True,  # noqa: E712
        )
        result = await self.db.execute(stmt)
        position = result.scalar_one_or_none()

        portfolio_stmt = select(Portfolio).where(Portfolio.id == self.portfolio_id)
        portfolio_result = await self.db.execute(portfolio_stmt)
        portfolio = portfolio_result.scalar_one()

        if order.side == OrderSide.BUY:
            trade_value = fill_price * order.quantity
            portfolio.current_capital -= (trade_value + total_cost)

            if position:
                total_qty = position.quantity + order.quantity
                position.avg_buy_price = (
                    position.avg_buy_price * position.quantity + fill_price * order.quantity
                ) / total_qty
                position.quantity = total_qty
            else:
                position = Position(
                    portfolio_id=self.portfolio_id,
                    instrument_id="",
                    symbol=order.symbol,
                    exchange=order.exchange,
                    quantity=order.quantity,
                    avg_buy_price=fill_price,
                    current_price=fill_price,
                )
                self.db.add(position)

        elif order.side == OrderSide.SELL and position:
            trade_value = fill_price * order.quantity
            realized_pnl = (fill_price - position.avg_buy_price) * order.quantity - total_cost
            portfolio.current_capital += (trade_value - total_cost)
            position.realized_pnl += realized_pnl
            position.quantity -= order.quantity
            if position.quantity <= 0:
                position.is_open = False
