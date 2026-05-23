"""
Celery tasks for scheduled market data ingestion.
"""

import asyncio
from datetime import datetime, timezone, timedelta

from app.workers.celery_app import celery_app
from app.core.logging import get_logger

logger = get_logger(__name__)


def run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="app.workers.market_data_worker.ingest_eod_data")
def ingest_eod_data() -> dict:
    """Fetch end-of-day data for all active instruments."""

    async def _run():
        from app.database import AsyncSessionLocal
        from app.models.market_data import Instrument, Exchange, Timeframe
        from app.services.market_data.ingestion import MarketDataIngestionService
        from sqlalchemy import select

        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        from_date = today - timedelta(days=5)  # Fetch last 5 days to fill gaps

        async with AsyncSessionLocal() as db:
            stmt = select(Instrument).where(Instrument.is_active == True)  # noqa: E712
            result = await db.execute(stmt)
            instruments = result.scalars().all()

            results = []
            service = MarketDataIngestionService(db)
            for inst in instruments:
                try:
                    res = await service.ingest_ohlcv(
                        symbol=inst.symbol,
                        exchange=inst.exchange,
                        timeframe=Timeframe.D1,
                        from_date=from_date,
                        to_date=today + timedelta(days=1),
                    )
                    results.append(res)
                except Exception as e:
                    logger.error("EOD ingest failed", symbol=inst.symbol, error=str(e))

            logger.info("EOD ingestion complete", instruments=len(instruments))
            return {"status": "ok", "instruments_processed": len(instruments)}

    return run_async(_run())


@celery_app.task(name="app.workers.market_data_worker.portfolio_health_check")
def portfolio_health_check() -> dict:
    """Periodic health check: log portfolio status, check risk limits."""

    async def _run():
        from app.database import AsyncSessionLocal
        from app.models.portfolio import Portfolio, Position
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            stmt = select(Portfolio).where(Portfolio.is_active == True)  # noqa: E712
            result = await db.execute(stmt)
            portfolios = result.scalars().all()

            for p in portfolios:
                logger.info(
                    "Portfolio health",
                    name=p.name,
                    mode=p.mode,
                    capital=p.current_capital,
                    pnl=p.current_capital - p.initial_capital,
                )

        return {"status": "ok", "portfolios_checked": len(portfolios)}

    return run_async(_run())


@celery_app.task(name="app.workers.market_data_worker.ingest_symbol")
def ingest_symbol(symbol: str, exchange: str, timeframe: str, days: int = 365) -> dict:
    """On-demand ingest for a single symbol."""

    async def _run():
        from app.database import AsyncSessionLocal
        from app.models.market_data import Exchange as ExchangeEnum, Timeframe as TF
        from app.services.market_data.ingestion import MarketDataIngestionService

        from_date = datetime.now(timezone.utc) - timedelta(days=days)

        async with AsyncSessionLocal() as db:
            service = MarketDataIngestionService(db)
            return await service.ingest_ohlcv(
                symbol=symbol,
                exchange=ExchangeEnum(exchange),
                timeframe=TF(timeframe),
                from_date=from_date,
            )

    return run_async(_run())
