import enum
from datetime import datetime

from sqlalchemy import (
    BigInteger, DateTime, Enum, Float, Index, Integer,
    String, UniqueConstraint, Boolean,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Exchange(str, enum.Enum):
    NSE = "NSE"
    BSE = "BSE"
    NFO = "NFO"      # NSE F&O
    MCX = "MCX"      # Commodities
    CDS = "CDS"      # Currency
    CRYPTO = "CRYPTO"


class InstrumentType(str, enum.Enum):
    EQ = "EQ"            # Equity
    FUT = "FUT"          # Futures
    CE = "CE"            # Call option
    PE = "PE"            # Put option
    ETF = "ETF"
    CRYPTO = "CRYPTO"


class Timeframe(str, enum.Enum):
    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    M30 = "30m"
    H1 = "1h"
    H4 = "4h"
    D1 = "1d"
    W1 = "1w"


class Instrument(Base):
    __tablename__ = "instruments"

    symbol: Mapped[str] = mapped_column(String(50), nullable=False)
    exchange: Mapped[Exchange] = mapped_column(Enum(Exchange), nullable=False)
    instrument_type: Mapped[InstrumentType] = mapped_column(Enum(InstrumentType), nullable=False)
    name: Mapped[str | None] = mapped_column(String(200))
    isin: Mapped[str | None] = mapped_column(String(20))
    lot_size: Mapped[int] = mapped_column(Integer, default=1)
    tick_size: Mapped[float] = mapped_column(Float, default=0.05)
    expiry: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    strike: Mapped[float | None] = mapped_column(Float)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    broker_token: Mapped[str | None] = mapped_column(String(50))  # Kite instrument token
    currency: Mapped[str] = mapped_column(String(10), default="INR")

    candles: Mapped[list["OHLCVCandle"]] = relationship(back_populates="instrument")
    ticks: Mapped[list["Tick"]] = relationship(back_populates="instrument")

    __table_args__ = (
        UniqueConstraint("symbol", "exchange", "instrument_type", name="uq_instrument"),
        Index("ix_instrument_symbol_exchange", "symbol", "exchange"),
        Index("ix_instrument_active", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<Instrument {self.symbol}:{self.exchange}>"


class OHLCVCandle(Base):
    __tablename__ = "ohlcv_candles"

    instrument_id: Mapped[str] = mapped_column(
        String(36), nullable=False, index=True
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    timeframe: Mapped[Timeframe] = mapped_column(Enum(Timeframe), nullable=False)
    open: Mapped[float] = mapped_column(Float, nullable=False)
    high: Mapped[float] = mapped_column(Float, nullable=False)
    low: Mapped[float] = mapped_column(Float, nullable=False)
    close: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, default=0)
    oi: Mapped[int | None] = mapped_column(BigInteger)  # Open interest (for F&O)
    is_complete: Mapped[bool] = mapped_column(Boolean, default=True)

    instrument: Mapped["Instrument"] = relationship(
        "Instrument",
        primaryjoin="OHLCVCandle.instrument_id == foreign(Instrument.id)",
        back_populates="candles",
        viewonly=True,
    )

    __table_args__ = (
        UniqueConstraint("instrument_id", "timestamp", "timeframe", name="uq_candle"),
        Index("ix_candle_instrument_timeframe_ts", "instrument_id", "timeframe", "timestamp"),
    )

    def __repr__(self) -> str:
        return f"<OHLCVCandle {self.instrument_id} {self.timestamp} {self.timeframe}>"


class Tick(Base):
    __tablename__ = "ticks"

    instrument_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ltp: Mapped[float] = mapped_column(Float, nullable=False)  # Last traded price
    bid: Mapped[float | None] = mapped_column(Float)
    ask: Mapped[float | None] = mapped_column(Float)
    bid_qty: Mapped[int | None] = mapped_column(Integer)
    ask_qty: Mapped[int | None] = mapped_column(Integer)
    volume: Mapped[int | None] = mapped_column(BigInteger)
    oi: Mapped[int | None] = mapped_column(BigInteger)

    instrument: Mapped["Instrument"] = relationship(
        "Instrument",
        primaryjoin="Tick.instrument_id == foreign(Instrument.id)",
        back_populates="ticks",
        viewonly=True,
    )

    __table_args__ = (
        Index("ix_tick_instrument_ts", "instrument_id", "timestamp"),
    )
