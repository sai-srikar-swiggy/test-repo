"""
Live trading engine.
Orchestrates order submission, risk checks, kill switch, and reconciliation.
"""

from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.logging import get_logger
from app.core.exceptions import KillSwitchActiveError
from app.models.orders import Order, OrderStatus, OrderType, OrderSide, Trade
from app.models.portfolio import Portfolio, Position
from app.schemas.orders import OrderCreate
from app.services.live_trading.kite_broker import KiteBroker
from app.services.live_trading.kill_switch import KillSwitch
from app.services.risk.manager import RiskManager
from app.websockets.manager import ws_manager

logger = get_logger(__name__)


class LiveTradingEngine:
    """
    Routes orders through: kill switch → risk checks → broker → DB record.
    """

    def __init__(self, db: AsyncSession, portfolio_id: str) -> None:
        self.db = db
        self.portfolio_id = portfolio_id
        self.broker = KiteBroker()
        self.kill_switch = KillSwitch(portfolio_id)
        self.risk_manager = RiskManager(db, portfolio_id)

    async def submit_order(self, order_req: OrderCreate, current_price: float) -> Order:
        # 1. Kill switch check
        if await self.kill_switch.is_active():
            reason = await self.kill_switch.get_reason()
            raise KillSwitchActiveError()

        # 2. Risk checks
        await self.risk_manager.check_order(order_req, current_price)

        # 3. Create order in DB (status PENDING)
        order = Order(
            portfolio_id=self.portfolio_id,
            strategy_id=order_req.strategy_id,
            instrument_id="",
            symbol=order_req.symbol,
            exchange=order_req.exchange,
            order_type=order_req.order_type,
            side=order_req.side,
            product_type=order_req.product_type,
            quantity=order_req.quantity,
            price=order_req.price,
            trigger_price=order_req.trigger_price,
            status=OrderStatus.PENDING,
            placed_at=datetime.now(timezone.utc),
            tag=order_req.tag,
        )
        self.db.add(order)
        await self.db.flush()

        # 4. Place with broker
        try:
            broker_order_id = await self.broker.place_order(
                symbol=order_req.symbol,
                exchange=order_req.exchange,
                side=order_req.side.value,
                order_type=order_req.order_type.value,
                quantity=int(order_req.quantity),
                price=order_req.price,
                trigger_price=order_req.trigger_price,
                product=order_req.product_type.value,
                tag=order_req.tag,
            )
            order.broker_order_id = broker_order_id
            order.status = OrderStatus.OPEN
        except Exception as e:
            order.status = OrderStatus.REJECTED
            order.rejection_reason = str(e)
            logger.error("Live order rejected", symbol=order.symbol, error=str(e))
            await self.db.flush()
            raise

        await self.db.flush()

        logger.info(
            "Live order submitted",
            broker_order_id=order.broker_order_id,
            symbol=order.symbol,
            side=order.side,
            qty=order.quantity,
        )

        # 5. Broadcast to WebSocket
        await ws_manager.broadcast_portfolio(
            self.portfolio_id,
            {
                "event": "order_placed",
                "order_id": str(order.id),
                "broker_order_id": order.broker_order_id,
                "symbol": order.symbol,
                "side": str(order.side),
                "quantity": order.quantity,
                "status": order.status,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

        return order

    async def reconcile_positions(self) -> dict:
        """
        Fetch live positions from broker and compare with DB.
        Returns any discrepancies found.
        """
        try:
            broker_positions = await self.broker.get_positions()
        except Exception as e:
            logger.error("Reconciliation failed – cannot fetch broker positions", error=str(e))
            return {"error": str(e), "discrepancies": []}

        stmt = select(Position).where(
            Position.portfolio_id == self.portfolio_id,
            Position.is_open == True,  # noqa: E712
        )
        result = await self.db.execute(stmt)
        db_positions = {p.symbol: p for p in result.scalars().all()}

        broker_map = {p["tradingsymbol"]: p for p in broker_positions}
        discrepancies = []

        for symbol, db_pos in db_positions.items():
            if symbol not in broker_map:
                discrepancies.append({"type": "MISSING_IN_BROKER", "symbol": symbol, "db_qty": db_pos.quantity})
            else:
                broker_qty = broker_map[symbol].get("quantity", 0)
                if abs(db_pos.quantity - broker_qty) > 0.01:
                    discrepancies.append({
                        "type": "QTY_MISMATCH",
                        "symbol": symbol,
                        "db_qty": db_pos.quantity,
                        "broker_qty": broker_qty,
                    })

        if discrepancies:
            logger.warning("Position discrepancies found", count=len(discrepancies))

        return {"discrepancies": discrepancies, "checked_at": datetime.now(timezone.utc).isoformat()}
