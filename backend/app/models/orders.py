import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class OrderSide(str, enum.Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, enum.Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    SL = "SL"         # Stop-loss market
    SL_LIMIT = "SL_LIMIT"


class OrderStatus(str, enum.Enum):
    PENDING = "PENDING"
    OPEN = "OPEN"
    PARTIAL = "PARTIAL"
    COMPLETE = "COMPLETE"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class ProductType(str, enum.Enum):
    CNC = "CNC"    # Cash and carry (delivery)
    MIS = "MIS"    # Margin intraday
    NRML = "NRML"  # Normal (F&O)


class Order(Base):
    __tablename__ = "orders"

    portfolio_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False
    )
    strategy_id: Mapped[str | None] = mapped_column(String(36))
    instrument_id: Mapped[str] = mapped_column(String(36), nullable=False)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)
    exchange: Mapped[str] = mapped_column(String(20), nullable=False)

    order_type: Mapped[OrderType] = mapped_column(Enum(OrderType), nullable=False)
    side: Mapped[OrderSide] = mapped_column(Enum(OrderSide), nullable=False)
    product_type: Mapped[ProductType] = mapped_column(Enum(ProductType), default=ProductType.CNC)
    status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus), default=OrderStatus.PENDING, nullable=False
    )

    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    filled_quantity: Mapped[float] = mapped_column(Float, default=0.0)
    price: Mapped[float | None] = mapped_column(Float)        # For LIMIT orders
    trigger_price: Mapped[float | None] = mapped_column(Float)  # For SL orders
    average_price: Mapped[float | None] = mapped_column(Float)

    broker_order_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    tag: Mapped[str | None] = mapped_column(String(100))
    placed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    meta: Mapped[dict | None] = mapped_column(JSONB)

    trades: Mapped[list["Trade"]] = relationship(back_populates="order", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_order_portfolio_status", "portfolio_id", "status"),
        Index("ix_order_strategy", "strategy_id"),
        Index("ix_order_broker_id", "broker_order_id"),
    )

    @property
    def remaining_quantity(self) -> float:
        return self.quantity - self.filled_quantity

    @property
    def is_complete(self) -> bool:
        return self.status in (OrderStatus.COMPLETE, OrderStatus.CANCELLED, OrderStatus.REJECTED)

    def __repr__(self) -> str:
        return f"<Order {self.side} {self.quantity} {self.symbol} @ {self.price} [{self.status}]>"


class Trade(Base):
    """Individual fill record for an order."""

    __tablename__ = "trades"

    order_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    portfolio_id: Mapped[str] = mapped_column(String(36), nullable=False)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)

    fill_price: Mapped[float] = mapped_column(Float, nullable=False)
    fill_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    commission: Mapped[float] = mapped_column(Float, default=0.0)
    stt: Mapped[float] = mapped_column(Float, default=0.0)   # Securities Transaction Tax
    other_charges: Mapped[float] = mapped_column(Float, default=0.0)
    pnl: Mapped[float | None] = mapped_column(Float)

    broker_trade_id: Mapped[str | None] = mapped_column(String(100))
    filled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    order: Mapped["Order"] = relationship(back_populates="trades")

    __table_args__ = (
        Index("ix_trade_order", "order_id"),
        Index("ix_trade_portfolio", "portfolio_id"),
    )

    @property
    def total_cost(self) -> float:
        return self.commission + self.stt + self.other_charges

    def __repr__(self) -> str:
        return f"<Trade {self.symbol} qty={self.fill_quantity} @ {self.fill_price}>"
