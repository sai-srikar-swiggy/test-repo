import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class BacktestStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"
    CANCELLED = "cancelled"


class BacktestRun(Base):
    __tablename__ = "backtest_runs"

    strategy_id: Mapped[str | None] = mapped_column(String(36))
    strategy_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[BacktestStatus] = mapped_column(
        Enum(BacktestStatus), default=BacktestStatus.PENDING
    )

    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    initial_capital: Mapped[float] = mapped_column(Float, nullable=False, default=1_000_000.0)
    parameters: Mapped[dict] = mapped_column(JSONB, default=dict)
    symbols: Mapped[list | None] = mapped_column(JSONB)
    timeframe: Mapped[str] = mapped_column(String(10), default="1d")

    # Commission / slippage config
    commission_pct: Mapped[float] = mapped_column(Float, default=0.0003)  # 0.03%
    slippage_pct: Mapped[float] = mapped_column(Float, default=0.0005)    # 0.05%
    stt_pct: Mapped[float] = mapped_column(Float, default=0.001)          # 0.1% on sell

    # Results
    final_capital: Mapped[float | None] = mapped_column(Float)
    total_return_pct: Mapped[float | None] = mapped_column(Float)
    cagr: Mapped[float | None] = mapped_column(Float)
    sharpe_ratio: Mapped[float | None] = mapped_column(Float)
    sortino_ratio: Mapped[float | None] = mapped_column(Float)
    max_drawdown_pct: Mapped[float | None] = mapped_column(Float)
    win_rate: Mapped[float | None] = mapped_column(Float)
    profit_factor: Mapped[float | None] = mapped_column(Float)
    total_trades: Mapped[int | None] = mapped_column(Integer)
    winning_trades: Mapped[int | None] = mapped_column(Integer)
    losing_trades: Mapped[int | None] = mapped_column(Integer)
    avg_win: Mapped[float | None] = mapped_column(Float)
    avg_loss: Mapped[float | None] = mapped_column(Float)
    exposure_pct: Mapped[float | None] = mapped_column(Float)
    annualized_volatility: Mapped[float | None] = mapped_column(Float)

    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    equity_curve: Mapped[list | None] = mapped_column(JSONB)  # [{ts, equity}, ...]
    drawdown_curve: Mapped[list | None] = mapped_column(JSONB)

    trades: Mapped[list["BacktestTrade"]] = relationship(
        back_populates="backtest", cascade="all, delete-orphan"
    )
    metrics: Mapped[list["BacktestMetric"]] = relationship(
        back_populates="backtest", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_backtest_status", "status"),
        Index("ix_backtest_strategy", "strategy_id"),
    )

    def __repr__(self) -> str:
        return f"<BacktestRun {self.strategy_name} {self.start_date:%Y-%m-%d}–{self.end_date:%Y-%m-%d} [{self.status}]>"


class BacktestTrade(Base):
    __tablename__ = "backtest_trades"

    backtest_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("backtest_runs.id", ondelete="CASCADE"), nullable=False
    )
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)
    side: Mapped[str] = mapped_column(String(10), nullable=False)  # BUY / SELL

    entry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    exit_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    exit_price: Mapped[float | None] = mapped_column(Float)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)

    gross_pnl: Mapped[float | None] = mapped_column(Float)
    commission: Mapped[float] = mapped_column(Float, default=0.0)
    net_pnl: Mapped[float | None] = mapped_column(Float)
    pnl_pct: Mapped[float | None] = mapped_column(Float)
    holding_periods: Mapped[int | None] = mapped_column(Integer)  # bars held
    mae: Mapped[float | None] = mapped_column(Float)  # Max adverse excursion
    mfe: Mapped[float | None] = mapped_column(Float)  # Max favorable excursion
    is_open: Mapped[bool] = mapped_column(Boolean, default=False)

    backtest: Mapped["BacktestRun"] = relationship(back_populates="trades")

    __table_args__ = (Index("ix_backtest_trade_backtest", "backtest_id"),)


class BacktestMetric(Base):
    """Stores additional / custom metrics for a backtest run."""

    __tablename__ = "backtest_metrics"

    backtest_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("backtest_runs.id", ondelete="CASCADE"), nullable=False
    )
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False)
    metric_value: Mapped[float | None] = mapped_column(Float)
    metric_str: Mapped[str | None] = mapped_column(String(500))
    category: Mapped[str | None] = mapped_column(String(50))

    backtest: Mapped["BacktestRun"] = relationship(back_populates="metrics")

    __table_args__ = (Index("ix_backtest_metric_backtest", "backtest_id"),)
