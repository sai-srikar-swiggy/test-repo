"""
Zerodha Kite Connect data provider.
Requires valid API key + access token (obtained after daily OAuth login).
"""

import asyncio
from datetime import datetime, timedelta

import pandas as pd
import pytz
from tenacity import retry, stop_after_attempt, wait_exponential

from app.models.market_data import Exchange, Timeframe
from app.services.market_data.base import BaseDataProvider
from app.core.logging import get_logger
from app.config import settings

logger = get_logger(__name__)

_TF_MAP = {
    Timeframe.M1: "minute",
    Timeframe.M5: "5minute",
    Timeframe.M15: "15minute",
    Timeframe.M30: "30minute",
    Timeframe.H1: "60minute",
    Timeframe.H4: "60minute",
    Timeframe.D1: "day",
    Timeframe.W1: "day",
}

IST = pytz.timezone("Asia/Kolkata")
UTC = pytz.utc
# Kite API max days per request (varies by interval)
_MAX_DAYS = {
    "minute": 60, "5minute": 100, "15minute": 200,
    "30minute": 200, "60minute": 400, "day": 2000,
}


class KiteProvider(BaseDataProvider):
    name = "kite"

    def __init__(self) -> None:
        self._kite = None

    def _get_kite(self):
        if self._kite is None:
            from kiteconnect import KiteConnect
            kite = KiteConnect(api_key=settings.kite_api_key)
            if settings.kite_access_token:
                kite.set_access_token(settings.kite_access_token)
            self._kite = kite
        return self._kite

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10), reraise=True)
    async def fetch_ohlcv(
        self,
        symbol: str,
        exchange: Exchange,
        timeframe: Timeframe,
        from_date: datetime,
        to_date: datetime,
    ) -> pd.DataFrame:
        kite = self._get_kite()
        interval = _TF_MAP.get(timeframe, "day")
        max_days = _MAX_DAYS.get(interval, 60)

        # Kite requires instrument token; look it up
        instruments = await self._get_instruments(exchange)
        token_row = instruments[instruments["tradingsymbol"] == symbol]
        if token_row.empty:
            raise ValueError(f"Instrument token not found for {symbol} on {exchange}")
        instrument_token = int(token_row.iloc[0]["instrument_token"])

        # Chunk requests to stay within API limits
        loop = asyncio.get_event_loop()
        all_chunks: list[pd.DataFrame] = []
        chunk_start = from_date

        while chunk_start < to_date:
            chunk_end = min(chunk_start + timedelta(days=max_days), to_date)

            chunk = await loop.run_in_executor(
                None,
                lambda s=chunk_start, e=chunk_end: kite.historical_data(
                    instrument_token,
                    from_date=s.strftime("%Y-%m-%d %H:%M:%S"),
                    to_date=e.strftime("%Y-%m-%d %H:%M:%S"),
                    interval=interval,
                    continuous=False,
                    oi=False,
                ),
            )
            if chunk:
                all_chunks.append(pd.DataFrame(chunk))
            chunk_start = chunk_end

        if not all_chunks:
            return pd.DataFrame()

        df = pd.concat(all_chunks, ignore_index=True)
        df = df.rename(columns={"date": "timestamp"})
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        df = df[["timestamp", "open", "high", "low", "close", "volume"]].sort_values("timestamp")
        return df.reset_index(drop=True)

    async def _get_instruments(self, exchange: Exchange) -> pd.DataFrame:
        kite = self._get_kite()
        loop = asyncio.get_event_loop()
        raw = await loop.run_in_executor(None, lambda: kite.instruments(exchange.value))
        return pd.DataFrame(raw)

    async def fetch_instruments(self, exchange: Exchange) -> pd.DataFrame:
        return await self._get_instruments(exchange)

    async def is_healthy(self) -> bool:
        try:
            kite = self._get_kite()
            loop = asyncio.get_event_loop()
            profile = await loop.run_in_executor(None, kite.profile)
            return bool(profile)
        except Exception:
            return False
