import enum
from datetime import datetime

from sqlalchemy import (
    DateTime, Enum, Float, ForeignKey,
    Index, String, Boolean, Text,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class PortfolioMode(str, enum.Enum):
    PAPER = "paper"
    LIVE = "live"
    BACKTEST = "backtest"


class Portfolio(Base):
    __tablename__ = "portfolios"

    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    mode: Mapped[PortfolioMode] = mapped_column(Enum(PortfolioMode), nullable=False)
    initial_capital: Mapped[float] = mapped_column(Float, nullable=False)
    current_capital: Mapped[float] = mapped_column(Float, nullable=False)
    broker: Mapped[str | None] = mapped_column(String(50))  # e.g. "zerodha"
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    config: Mapped[dict | None] = mapped_column(JSONB)

    positions: Mapped[list["Position"]] = relationship(
        back_populates="portfolio", cascade="all, delete-orphan"
    )
    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="portfolio", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_portfolio_mode_active", "mode", "is_active"),)

    @property
    def total_unrealized_pnl(self) -> float:
        return sum(p.unrealized_pnl for p in self.positions if p.is_open)

    def __repr__(self) -> str:
        return f"<Portfolio {self.name} [{self.mode}]>"


class Position(Base):
    __tablename__ = "positions"

    portfolio_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(String(36), nullable=False)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)
    exchange: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    avg_buy_price: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    current_price: Mapped[float] = mapped_column(Float, default=0.0)
    realized_pnl: Mapped[float] = mapped_column(Float, default=0.0)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True)
    last_updated: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    portfolio: Mapped["Portfolio"] = relationship(back_populates="positions")

    __table_args__ = (
        Index("ix_position_portfolio_symbol", "portfolio_id", "symbol"),
        Index("ix_position_open", "portfolio_id", "is_open"),
    )

    @property
    def market_value(self) -> float:
        return self.quantity * self.current_price

    @property
    def cost_basis(self) -> float:
        return self.quantity * self.avg_buy_price

    @property
    def unrealized_pnl(self) -> float:
        return self.market_value - self.cost_basis

    @property
    def unrealized_pnl_pct(self) -> float:
        if self.cost_basis == 0:
            return 0.0
        return (self.unrealized_pnl / self.cost_basis) * 100

    def __repr__(self) -> str:
        return f"<Position {self.symbol} qty={self.quantity}>"


class TransactionType(str, enum.Enum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    FEE = "fee"
    DIVIDEND = "dividend"
    TRADE_BUY = "trade_buy"
    TRADE_SELL = "trade_sell"


class Transaction(Base):
    __tablename__ = "transactions"

    portfolio_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False
    )
    transaction_type: Mapped[TransactionType] = mapped_column(Enum(TransactionType), nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    reference_id: Mapped[str | None] = mapped_column(String(100))
    metadata: Mapped[dict | None] = mapped_column(JSONB)

    portfolio: Mapped["Portfolio"] = relationship(back_populates="transactions")

    __table_args__ = (Index("ix_transaction_portfolio", "portfolio_id"),)
