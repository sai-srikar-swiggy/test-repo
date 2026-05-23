"""
Market data ingestion service.
Orchestrates fetching from a provider, validating, and storing to DB.
"""

from datetime import datetime, timezone

import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from app.config import settings
from app.core.logging import get_logger
from app.models.market_data import Exchange, Instrument, OHLCVCandle, Timeframe
from app.services.market_data.base import BaseDataProvider
from app.services.market_data.validation import validate_ohlcv
from app.services.market_data.yfinance_provider import YFinanceProvider
from app.services.market_data.kite_provider import KiteProvider

logger = get_logger(__name__)


def get_provider() -> BaseDataProvider:
    source = settings.market_data_source.lower()
    if source == "kite":
        return KiteProvider()
    return YFinanceProvider()


class MarketDataIngestionService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.provider = get_provider()

    async def ingest_ohlcv(
        self,
        symbol: str,
        exchange: Exchange,
        timeframe: Timeframe,
        from_date: datetime,
        to_date: datetime | None = None,
        force_refresh: bool = False,
    ) -> dict:
        """
        Main entry point: fetch, validate, and upsert OHLCV candles.
        Returns a summary dict with ingestion stats.
        """
        to_date = to_date or datetime.now(timezone.utc)
        logger.info(
            "Starting ingestion",
            symbol=symbol, exchange=exchange, timeframe=timeframe,
            from_date=from_date, to_date=to_date,
        )

        # Resolve instrument
        instrument = await self._get_or_create_instrument(symbol, exchange)

        if force_refresh:
            await self._delete_candles(str(instrument.id), exchange, timeframe, from_date, to_date)

        # Fetch from provider
        try:
            df = await self.provider.fetch_ohlcv(symbol, exchange, timeframe, from_date, to_date)
        except Exception as e:
            logger.error("Provider fetch failed", symbol=symbol, error=str(e))
            raise

        if df.empty:
            logger.warning("No data returned", symbol=symbol)
            return {"symbol": symbol, "rows_inserted": 0, "rows_skipped": 0, "issues": []}

        # Validate
        df, validation_result = validate_ohlcv(df, symbol)
        if not validation_result.is_valid and df.empty:
            raise ValueError(f"All data for {symbol} was invalid: {validation_result.issues}")

        # Upsert
        inserted, skipped = await self._upsert_candles(
            str(instrument.id), timeframe, df
        )

        logger.info(
            "Ingestion complete",
            symbol=symbol, inserted=inserted, skipped=skipped,
            validation_issues=validation_result.issues,
        )

        return {
            "symbol": symbol,
            "exchange": exchange,
            "timeframe": timeframe,
            "rows_inserted": inserted,
            "rows_skipped": skipped,
            "issues": validation_result.issues,
        }

    async def _get_or_create_instrument(self, symbol: str, exchange: Exchange) -> Instrument:
        stmt = select(Instrument).where(
            Instrument.symbol == symbol,
            Instrument.exchange == exchange,
        )
        result = await self.db.execute(stmt)
        instrument = result.scalar_one_or_none()

        if instrument is None:
            instrument = Instrument(
                symbol=symbol,
                exchange=exchange,
                instrument_type="EQ",
                name=symbol,
            )
            self.db.add(instrument)
            await self.db.flush()
            logger.info("Created new instrument", symbol=symbol, exchange=exchange)

        return instrument

    async def _delete_candles(
        self,
        instrument_id: str,
        exchange: Exchange,
        timeframe: Timeframe,
        from_date: datetime,
        to_date: datetime,
    ) -> None:
        stmt = delete(OHLCVCandle).where(
            OHLCVCandle.instrument_id == instrument_id,
            OHLCVCandle.timeframe == timeframe,
            OHLCVCandle.timestamp >= from_date,
            OHLCVCandle.timestamp <= to_date,
        )
        await self.db.execute(stmt)

    async def _upsert_candles(
        self,
        instrument_id: str,
        timeframe: Timeframe,
        df: pd.DataFrame,
    ) -> tuple[int, int]:
        """Insert new candles, skip existing (by timestamp uniqueness)."""
        # Load existing timestamps for this range
        min_ts = df["timestamp"].min()
        max_ts = df["timestamp"].max()

        stmt = select(OHLCVCandle.timestamp).where(
            OHLCVCandle.instrument_id == instrument_id,
            OHLCVCandle.timeframe == timeframe,
            OHLCVCandle.timestamp >= min_ts,
            OHLCVCandle.timestamp <= max_ts,
        )
        result = await self.db.execute(stmt)
        existing_ts = {row[0] for row in result.fetchall()}

        inserted = 0
        skipped = 0
        new_candles = []

        for _, row in df.iterrows():
            ts = row["timestamp"]
            if hasattr(ts, "to_pydatetime"):
                ts = ts.to_pydatetime()
            if ts in existing_ts:
                skipped += 1
                continue

            new_candles.append(
                OHLCVCandle(
                    instrument_id=instrument_id,
                    timestamp=ts,
                    timeframe=timeframe,
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=int(row.get("volume", 0)),
                )
            )
            inserted += 1

        if new_candles:
            self.db.add_all(new_candles)
            await self.db.flush()

        return inserted, skipped

    async def get_candles_df(
        self,
        symbol: str,
        exchange: Exchange,
        timeframe: Timeframe,
        from_date: datetime,
        to_date: datetime,
    ) -> pd.DataFrame:
        """Load stored candles from DB into a DataFrame."""
        stmt = (
            select(OHLCVCandle)
            .join(Instrument, OHLCVCandle.instrument_id == Instrument.id.cast(str))
            .where(
                Instrument.symbol == symbol,
                Instrument.exchange == exchange,
                OHLCVCandle.timeframe == timeframe,
                OHLCVCandle.timestamp >= from_date,
                OHLCVCandle.timestamp <= to_date,
            )
            .order_by(OHLCVCandle.timestamp)
        )
        result = await self.db.execute(stmt)
        candles = result.scalars().all()

        if not candles:
            return pd.DataFrame()

        return pd.DataFrame([{
            "timestamp": c.timestamp,
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume,
        } for c in candles])
