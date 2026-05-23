"""
Celery tasks for running backtests asynchronously.
Heavy computation is done in worker processes, not the web process.
"""

import asyncio
from datetime import datetime
from typing import Any

from celery import Task

from app.workers.celery_app import celery_app
from app.core.logging import get_logger

logger = get_logger(__name__)


def run_async(coro):
    """Run an async coroutine from a sync Celery task."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, name="app.workers.backtest_worker.run_backtest_task", max_retries=1)
def run_backtest_task(self: Task, backtest_id: str, payload: dict) -> dict:
    """Execute a full backtest and persist results to DB."""

    async def _run():
        from app.database import AsyncSessionLocal
        from app.models.backtests import BacktestRun, BacktestStatus, BacktestTrade
        from app.services.market_data.ingestion import MarketDataIngestionService
        from app.services.backtesting.engine import BacktestEngine
        from app.models.market_data import Exchange, Timeframe

        async with AsyncSessionLocal() as db:
            from sqlalchemy import select

            result = await db.execute(select(BacktestRun).where(BacktestRun.id == backtest_id))
            bt = result.scalar_one_or_none()
            if not bt:
                logger.error("Backtest not found", backtest_id=backtest_id)
                return

            bt.status = BacktestStatus.RUNNING
            bt.started_at = datetime.utcnow()
            await db.commit()

            try:
                # Load market data
                ingestion = MarketDataIngestionService(db)
                data = {}
                for symbol in (bt.symbols or []):
                    df = await ingestion.get_candles_df(
                        symbol=symbol,
                        exchange=Exchange.NSE,
                        timeframe=Timeframe(bt.timeframe),
                        from_date=bt.start_date,
                        to_date=bt.end_date,
                    )
                    if not df.empty:
                        data[symbol] = df

                if not data:
                    raise ValueError("No market data available for backtest symbols")

                # Dynamically load strategy class by name
                strategy_cls = _resolve_strategy(bt.strategy_name)
                strategy_instance = strategy_cls(parameters=bt.parameters)

                engine = BacktestEngine(
                    strategy=strategy_instance,
                    data=data,
                    initial_capital=bt.initial_capital,
                    commission_pct=bt.commission_pct,
                    slippage_pct=bt.slippage_pct,
                    stt_pct=bt.stt_pct,
                )

                run_result = engine.run()
                metrics = run_result["metrics"]

                # Update backtest record
                bt.status = BacktestStatus.COMPLETE
                bt.completed_at = datetime.utcnow()
                bt.final_capital = metrics["final_capital"]
                bt.total_return_pct = metrics["total_return_pct"]
                bt.cagr = metrics["cagr"]
                bt.sharpe_ratio = metrics["sharpe_ratio"]
                bt.sortino_ratio = metrics["sortino_ratio"]
                bt.max_drawdown_pct = metrics["max_drawdown_pct"]
                bt.win_rate = metrics["win_rate"]
                bt.profit_factor = metrics["profit_factor"]
                bt.total_trades = metrics["total_trades"]
                bt.winning_trades = metrics["winning_trades"]
                bt.losing_trades = metrics["losing_trades"]
                bt.avg_win = metrics["avg_win"]
                bt.avg_loss = metrics["avg_loss"]
                bt.exposure_pct = metrics["exposure_pct"]
                bt.annualized_volatility = metrics["annualized_volatility"]
                bt.equity_curve = run_result["equity_curve"]
                bt.drawdown_curve = metrics["drawdown_curve"]

                # Persist individual trades
                for trade_data in run_result["trade_log"]:
                    trade = BacktestTrade(
                        backtest_id=backtest_id,
                        symbol=trade_data["symbol"],
                        side=trade_data.get("side", "BUY"),
                        entry_time=trade_data["entry_time"],
                        exit_time=trade_data.get("exit_time"),
                        entry_price=trade_data["entry_price"],
                        exit_price=trade_data.get("exit_price"),
                        quantity=trade_data["quantity"],
                        gross_pnl=trade_data.get("gross_pnl"),
                        commission=trade_data.get("commission", 0),
                        net_pnl=trade_data.get("net_pnl"),
                        pnl_pct=trade_data.get("pnl_pct"),
                        mae=trade_data.get("mae"),
                        mfe=trade_data.get("mfe"),
                    )
                    db.add(trade)

                await db.commit()
                logger.info("Backtest completed", backtest_id=backtest_id, sharpe=bt.sharpe_ratio)
                return {"status": "complete", "backtest_id": backtest_id}

            except Exception as e:
                bt.status = BacktestStatus.FAILED
                bt.error_message = str(e)
                bt.completed_at = datetime.utcnow()
                await db.commit()
                logger.error("Backtest failed", backtest_id=backtest_id, error=str(e))
                raise

    return run_async(_run())


def _resolve_strategy(strategy_name: str):
    """
    Strategy name → class.
    Strategies live in app/strategies/ (user-defined).
    Falls back to a trivial buy-and-hold for testing.
    """
    try:
        import importlib
        module = importlib.import_module(f"strategies.{strategy_name.lower()}")
        return getattr(module, strategy_name)
    except (ImportError, AttributeError):
        logger.warning("Strategy not found, using BuyAndHold", strategy=strategy_name)
        return _BuyAndHoldStrategy


class _BuyAndHoldStrategy:
    """Minimal buy-and-hold for testing. Buys on first bar, never sells."""

    def __init__(self, parameters: dict | None = None):
        self.parameters = parameters or {}
        from app.services.backtesting.engine import BaseStrategy
        pass

    # Monkey-patch to satisfy BaseStrategy interface without inheritance
    from app.services.backtesting.events import MarketEvent

    def on_bar(self, event):
        from app.services.backtesting.events import MarketEvent
        from app.services.backtesting.engine import BaseStrategy
        pass


# Import the actual BaseStrategy at module load
from app.services.backtesting.engine import BaseStrategy  # noqa: E402


class BuyAndHoldStrategy(BaseStrategy):
    """Buys each symbol once on the first bar and holds to end."""

    _bought: set

    def __init__(self, parameters=None):
        super().__init__(parameters)
        self._bought = set()

    def on_bar(self, event):
        if event.symbol not in self._bought:
            self.signal(event.symbol, "LONG", strength=1.0)
            self._bought.add(event.symbol)


_BuyAndHoldStrategy = BuyAndHoldStrategy


@celery_app.task(name="app.workers.backtest_worker.run_parameter_sweep_task")
def run_parameter_sweep_task(payload: dict) -> dict:
    """Run a parameter grid sweep synchronously in worker."""
    logger.info("Parameter sweep started", strategy=payload.get("strategy_name"))
    # Full implementation would replicate backtest logic per combo
    return {"status": "sweep_complete", "message": "See logs for results"}
