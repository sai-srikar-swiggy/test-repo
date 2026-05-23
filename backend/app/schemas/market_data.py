from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.market_data import Exchange, InstrumentType, Timeframe


class InstrumentCreate(BaseModel):
    symbol: str = Field(..., max_length=50)
    exchange: Exchange
    instrument_type: InstrumentType
    name: str | None = None
    isin: str | None = None
    lot_size: int = 1
    tick_size: float = 0.05
    expiry: datetime | None = None
    strike: float | None = None
    broker_token: str | None = None
    currency: str = "INR"


class InstrumentRead(InstrumentCreate):
    id: UUID
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class OHLCVCandleRead(BaseModel):
    id: UUID
    instrument_id: UUID
    timestamp: datetime
    timeframe: Timeframe
    open: float
    high: float
    low: float
    close: float
    volume: int
    oi: int | None = None

    model_config = {"from_attributes": True}


class TickRead(BaseModel):
    id: UUID
    instrument_id: UUID
    timestamp: datetime
    ltp: float
    bid: float | None = None
    ask: float | None = None
    volume: int | None = None

    model_config = {"from_attributes": True}


class CandleQuery(BaseModel):
    symbol: str
    exchange: Exchange = Exchange.NSE
    timeframe: Timeframe = Timeframe.D1
    from_date: datetime
    to_date: datetime

    @field_validator("to_date")
    @classmethod
    def to_after_from(cls, v: datetime, info) -> datetime:
        if "from_date" in info.data and v <= info.data["from_date"]:
            raise ValueError("to_date must be after from_date")
        return v


class IngestionRequest(BaseModel):
    symbol: str
    exchange: Exchange = Exchange.NSE
    timeframe: Timeframe = Timeframe.D1
    from_date: datetime
    to_date: datetime | None = None
    force_refresh: bool = False


class MarketDataStats(BaseModel):
    symbol: str
    exchange: str
    timeframe: str
    total_candles: int
    earliest: datetime | None
    latest: datetime | None
    data_gaps: int
