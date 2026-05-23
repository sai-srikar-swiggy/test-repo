"""
Risk manager — the central gatekeeper for all trade requests.
Checks every order against portfolio-level risk limits before allowing execution.
"""

from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.logging import get_logger
from app.core.exceptions import InsufficientFundsError, RiskLimitBreachError, KillSwitchActiveError
from app.models.orders import Order, OrderSide, OrderStatus
from app.models.portfolio import Portfolio, Position
from app.models.risk import RiskConfig, RiskEvent, RiskEventType, RiskSeverity
from app.schemas.orders import OrderCreate

logger = get_logger(__name__)


class RiskManager:
    def __init__(self, db: AsyncSession, portfolio_id: str) -> None:
        self.db = db
        self.portfolio_id = portfolio_id

    async def get_risk_config(self) -> RiskConfig:
        stmt = select(RiskConfig).where(RiskConfig.portfolio_id == self.portfolio_id)
        result = await self.db.execute(stmt)
        config = result.scalar_one_or_none()
        if config is None:
            # Create default config
            config = RiskConfig(portfolio_id=self.portfolio_id)
            self.db.add(config)
            await self.db.flush()
        return config

    async def get_portfolio(self) -> Portfolio:
        stmt = select(Portfolio).where(Portfolio.id == self.portfolio_id)
        result = await self.db.execute(stmt)
        return result.scalar_one()

    async def check_order(self, order: OrderCreate, current_price: float) -> None:
        """
        Run all risk checks. Raises an exception if any check fails.
        All checks are quick DB/cache reads — no external calls.
        """
        config = await self.get_risk_config()
        portfolio = await self.get_portfolio()

        if config.kill_switch_active:
            raise KillSwitchActiveError()

        trade_value = current_price * order.quantity

        # 1. Sufficient cash check
        if order.side == OrderSide.BUY:
            if trade_value > portfolio.current_capital:
                raise InsufficientFundsError(trade_value, portfolio.current_capital)

        # 2. Single trade size limit
        max_trade_value = portfolio.current_capital * (config.max_single_trade_pct / 100)
        if trade_value > max_trade_value:
            await self._log_event(
                RiskEventType.POSITION_SIZE_BREACH, RiskSeverity.WARNING,
                f"Trade value ₹{trade_value:.0f} exceeds single trade limit ₹{max_trade_value:.0f}",
            )
            raise RiskLimitBreachError("single_trade_pct", trade_value, max_trade_value)

        # 3. Daily drawdown limit
        await self._check_daily_drawdown(config, portfolio)

        # 4. Position concentration check
        if order.side == OrderSide.BUY:
            await self._check_position_concentration(config, portfolio, order.symbol, trade_value)

        # 5. Max orders per day
        await self._check_daily_order_count(config)

        logger.debug("Risk checks passed", symbol=order.symbol, value=trade_value)

    async def _check_daily_drawdown(self, config: RiskConfig, portfolio: Portfolio) -> None:
        """Check if daily P&L has breached the configured limit."""
        # Simplified: compare current_capital to initial_capital for same-day context
        # In production, compare against start-of-day capital stored in Redis
        total_drawdown = (portfolio.initial_capital - portfolio.current_capital) / portfolio.initial_capital
        max_dd = config.max_daily_drawdown_pct / 100

        if total_drawdown >= max_dd:
            if config.auto_kill_on_daily_loss:
                config.kill_switch_active = True
                config.kill_switch_reason = f"Auto-kill: daily drawdown {total_drawdown*100:.2f}% >= {config.max_daily_drawdown_pct}%"
                await self.db.flush()
                logger.critical("Auto kill switch triggered", portfolio_id=self.portfolio_id)

            await self._log_event(
                RiskEventType.DAILY_DRAWDOWN_BREACH, RiskSeverity.CRITICAL,
                f"Daily drawdown {total_drawdown*100:.2f}% exceeded limit {config.max_daily_drawdown_pct}%",
            )
            raise RiskLimitBreachError("daily_drawdown_pct", total_drawdown * 100, config.max_daily_drawdown_pct)

    async def _check_position_concentration(
        self, config: RiskConfig, portfolio: Portfolio, symbol: str, additional_value: float
    ) -> None:
        """Check single stock and total exposure limits."""
        stmt = select(Position).where(
            Position.portfolio_id == self.portfolio_id,
            Position.is_open == True,  # noqa: E712
        )
        result = await self.db.execute(stmt)
        positions = result.scalars().all()

        total_exposure = sum(p.quantity * p.current_price for p in positions)
        symbol_exposure = sum(
            p.quantity * p.current_price for p in positions if p.symbol == symbol
        )

        new_total = total_exposure + additional_value
        total_pct = new_total / portfolio.current_capital * 100

        new_symbol = symbol_exposure + additional_value
        symbol_pct = new_symbol / portfolio.current_capital * 100

        if total_pct > config.max_portfolio_exposure_pct:
            await self._log_event(
                RiskEventType.EXPOSURE_BREACH, RiskSeverity.WARNING,
                f"Total exposure {total_pct:.1f}% would exceed limit {config.max_portfolio_exposure_pct}%",
            )
            raise RiskLimitBreachError("portfolio_exposure_pct", total_pct, config.max_portfolio_exposure_pct)

        if symbol_pct > config.max_single_stock_exposure_pct:
            await self._log_event(
                RiskEventType.CONCENTRATION_BREACH, RiskSeverity.WARNING,
                f"{symbol} exposure {symbol_pct:.1f}% would exceed {config.max_single_stock_exposure_pct}%",
            )
            raise RiskLimitBreachError("single_stock_exposure_pct", symbol_pct, config.max_single_stock_exposure_pct)

    async def _check_daily_order_count(self, config: RiskConfig) -> None:
        today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        stmt = select(func.count(Order.id)).where(
            Order.portfolio_id == self.portfolio_id,
            Order.placed_at >= today_start,
            Order.status != OrderStatus.REJECTED,
        )
        result = await self.db.execute(stmt)
        count = result.scalar() or 0

        if count >= config.max_orders_per_day:
            raise RiskLimitBreachError("max_orders_per_day", count, config.max_orders_per_day)

    async def _log_event(self, event_type: RiskEventType, severity: RiskSeverity, message: str) -> None:
        event = RiskEvent(
            portfolio_id=self.portfolio_id,
            event_type=event_type,
            severity=severity,
            message=message,
        )
        self.db.add(event)
        await self.db.flush()
        logger.warning("Risk event", type=event_type, severity=severity, message=message)
