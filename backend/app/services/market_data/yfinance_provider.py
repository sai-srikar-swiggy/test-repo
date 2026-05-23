"""
Yahoo Finance data provider — free, no API key, suitable for NSE historicals.
NSE symbols need ".NS" suffix (e.g. "RELIANCE.NS").
"""

import asyncio
from datetime import datetime

import pandas as pd
import pytz
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.models.market_data import Exchange, Timeframe
from app.services.market_data.base import BaseDataProvider
from app.core.logging import get_logger

logger = get_logger(__name__)

# Map internal timeframe to yfinance interval string
_TF_MAP = {
    Timeframe.M1: "1m",
    Timeframe.M5: "5m",
    Timeframe.M15: "15m",
    Timeframe.M30: "30m",
    Timeframe.H1: "1h",
    Timeframe.H4: "1h",   # yfinance has no 4h; caller should resample
    Timeframe.D1: "1d",
    Timeframe.W1: "1wk",
}

IST = pytz.timezone("Asia/Kolkata")
UTC = pytz.utc


class YFinanceProvider(BaseDataProvider):
    name = "yfinance"

    def _to_yf_symbol(self, symbol: str, exchange: Exchange) -> str:
        if exchange in (Exchange.NSE, Exchange.NFO):
            return f"{symbol}.NS"
        if exchange == Exchange.BSE:
            return f"{symbol}.BO"
        return symbol

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    async def fetch_ohlcv(
        self,
        symbol: str,
        exchange: Exchange,
        timeframe: Timeframe,
        from_date: datetime,
        to_date: datetime,
    ) -> pd.DataFrame:
        import yfinance as yf

        yf_symbol = self._to_yf_symbol(symbol, exchange)
        interval = _TF_MAP.get(timeframe, "1d")

        logger.info("Fetching OHLCV", provider=self.name, symbol=yf_symbol, interval=interval)

        # yfinance is blocking — run in thread pool
        loop = asyncio.get_event_loop()
        df: pd.DataFrame = await loop.run_in_executor(
            None,
            lambda: yf.download(
                yf_symbol,
                start=from_date,
                end=to_date,
                interval=interval,
                progress=False,
                auto_adjust=True,
            ),
        )

        if df.empty:
            logger.warning("Empty response", symbol=yf_symbol)
            return pd.DataFrame()

        # Normalize column names
        df = df.reset_index()

        # Handle MultiIndex columns from yfinance v0.2+
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [col[0].lower() if col[1] == "" else col[0].lower() for col in df.columns]
        else:
            df.columns = [c.lower() for c in df.columns]

        # Standardize timestamp column
        ts_col = "datetime" if "datetime" in df.columns else "date"
        df = df.rename(columns={ts_col: "timestamp"})

        # Ensure UTC timezone
        if df["timestamp"].dt.tz is None:
            df["timestamp"] = df["timestamp"].dt.tz_localize(UTC)
        else:
            df["timestamp"] = df["timestamp"].dt.tz_convert(UTC)

        df = df[["timestamp", "open", "high", "low", "close", "volume"]].copy()
        df = df.dropna(subset=["close"])
        df = df.sort_values("timestamp").reset_index(drop=True)

        logger.info("OHLCV fetched", symbol=yf_symbol, rows=len(df))
        return df

    async def fetch_instruments(self, exchange: Exchange) -> pd.DataFrame:
        # yfinance doesn't provide a full instrument list; return empty
        return pd.DataFrame()

    async def is_healthy(self) -> bool:
        try:
            import yfinance as yf
            loop = asyncio.get_event_loop()
            df = await loop.run_in_executor(
                None,
                lambda: yf.download("RELIANCE.NS", period="1d", progress=False),
            )
            return not df.empty
        except Exception:
            return False
