"""Abstract base class for all market data providers."""

from abc import ABC, abstractmethod
from datetime import datetime

import pandas as pd

from app.models.market_data import Exchange, Timeframe


class BaseDataProvider(ABC):
    """
    All concrete providers must implement this interface so
    the rest of the platform never depends on a specific broker.
    """

    name: str = "base"

    @abstractmethod
    async def fetch_ohlcv(
        self,
        symbol: str,
        exchange: Exchange,
        timeframe: Timeframe,
        from_date: datetime,
        to_date: datetime,
    ) -> pd.DataFrame:
        """
        Return a DataFrame with columns:
          timestamp (UTC, tz-aware), open, high, low, close, volume
        Rows sorted ascending by timestamp.
        """
        ...

    @abstractmethod
    async def fetch_instruments(self, exchange: Exchange) -> pd.DataFrame:
        """
        Return a DataFrame with columns:
          symbol, name, exchange, instrument_type, lot_size, tick_size,
          expiry, strike, broker_token
        """
        ...

    @abstractmethod
    async def is_healthy(self) -> bool:
        """Return True if the provider connection is functional."""
        ...

    async def validate_symbol(self, symbol: str, exchange: Exchange) -> bool:
        """Override for provider-specific symbol validation."""
        return True
