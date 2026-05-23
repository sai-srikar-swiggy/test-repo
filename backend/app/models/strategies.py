import enum

from sqlalchemy import Boolean, Enum, Float, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class StrategyStatus(str, enum.Enum):
    INACTIVE = "inactive"
    ACTIVE = "active"
    PAUSED = "paused"
    ERROR = "error"


class SignalDirection(str, enum.Enum):
    LONG = "LONG"
    SHORT = "SHORT"
    FLAT = "FLAT"   # Close position


class Strategy(Base):
    __tablename__ = "strategies"

    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    version: Mapped[str] = mapped_column(String(20), default="1.0.0")
    status: Mapped[StrategyStatus] = mapped_column(
        Enum(StrategyStatus), default=StrategyStatus.INACTIVE
    )
    portfolio_id: Mapped[str | None] = mapped_column(String(36))
    parameters: Mapped[dict] = mapped_column(JSONB, default=dict)
    allowed_symbols: Mapped[list | None] = mapped_column(JSONB)  # ["RELIANCE", "INFY"]
    universe: Mapped[str | None] = mapped_column(String(100))    # "NIFTY50", "custom"
    timeframe: Mapped[str | None] = mapped_column(String(10))
    is_long_only: Mapped[bool] = mapped_column(Boolean, default=True)

    signals: Mapped[list["Signal"]] = relationship(
        back_populates="strategy", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_strategy_status", "status"),)

    def __repr__(self) -> str:
        return f"<Strategy {self.name} [{self.status}]>"


class Signal(Base):
    __tablename__ = "signals"

    strategy_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("strategies.id", ondelete="CASCADE"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(String(36), nullable=False)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)
    direction: Mapped[SignalDirection] = mapped_column(Enum(SignalDirection), nullable=False)
    strength: Mapped[float] = mapped_column(Float, default=1.0)  # 0.0 – 1.0
    target_price: Mapped[float | None] = mapped_column(Float)
    stop_loss: Mapped[float | None] = mapped_column(Float)
    metadata: Mapped[dict | None] = mapped_column(JSONB)
    is_processed: Mapped[bool] = mapped_column(Boolean, default=False)

    strategy: Mapped["Strategy"] = relationship(back_populates="signals")

    __table_args__ = (
        Index("ix_signal_strategy_processed", "strategy_id", "is_processed"),
        Index("ix_signal_symbol", "symbol"),
    )

    def __repr__(self) -> str:
        return f"<Signal {self.symbol} {self.direction} strength={self.strength}>"
