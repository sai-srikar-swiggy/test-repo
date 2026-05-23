import enum

from sqlalchemy import Boolean, Enum, Float, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RiskSeverity(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class RiskEventType(str, enum.Enum):
    POSITION_SIZE_BREACH = "position_size_breach"
    DAILY_DRAWDOWN_BREACH = "daily_drawdown_breach"
    EXPOSURE_BREACH = "exposure_breach"
    CONCENTRATION_BREACH = "concentration_breach"
    CORRELATION_ALERT = "correlation_alert"
    VOLATILITY_ALERT = "volatility_alert"
    KILL_SWITCH_TRIGGERED = "kill_switch_triggered"
    KILL_SWITCH_RESET = "kill_switch_reset"
    MAX_LOSS_HIT = "max_loss_hit"


class RiskConfig(Base):
    """Per-portfolio risk configuration."""

    __tablename__ = "risk_configs"

    portfolio_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("portfolios.id", ondelete="CASCADE"), unique=True, nullable=False
    )

    # Position sizing
    max_position_size_pct: Mapped[float] = mapped_column(Float, default=5.0)   # % of portfolio
    max_single_trade_pct: Mapped[float] = mapped_column(Float, default=2.0)    # % per trade
    default_risk_per_trade_pct: Mapped[float] = mapped_column(Float, default=1.0)

    # Drawdown limits
    max_daily_drawdown_pct: Mapped[float] = mapped_column(Float, default=2.0)
    max_total_drawdown_pct: Mapped[float] = mapped_column(Float, default=15.0)

    # Exposure limits
    max_portfolio_exposure_pct: Mapped[float] = mapped_column(Float, default=80.0)
    max_sector_exposure_pct: Mapped[float] = mapped_column(Float, default=30.0)
    max_single_stock_exposure_pct: Mapped[float] = mapped_column(Float, default=10.0)

    # Volatility-adjusted sizing
    use_volatility_sizing: Mapped[bool] = mapped_column(Boolean, default=False)
    volatility_lookback_days: Mapped[int] = mapped_column(default=20)
    target_portfolio_volatility_pct: Mapped[float | None] = mapped_column(Float)

    # Kill switch
    kill_switch_active: Mapped[bool] = mapped_column(Boolean, default=False)
    kill_switch_reason: Mapped[str | None] = mapped_column(Text)
    auto_kill_on_daily_loss: Mapped[bool] = mapped_column(Boolean, default=True)

    # Max orders per day (sanity limit)
    max_orders_per_day: Mapped[int] = mapped_column(default=20)

    __table_args__ = (Index("ix_risk_config_portfolio", "portfolio_id"),)

    def __repr__(self) -> str:
        return f"<RiskConfig portfolio={self.portfolio_id}>"


class RiskEvent(Base):
    """Audit log of risk events and breaches."""

    __tablename__ = "risk_events"

    portfolio_id: Mapped[str] = mapped_column(String(36), nullable=False)
    event_type: Mapped[RiskEventType] = mapped_column(Enum(RiskEventType), nullable=False)
    severity: Mapped[RiskSeverity] = mapped_column(Enum(RiskSeverity), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict | None] = mapped_column(JSONB)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)

    __table_args__ = (
        Index("ix_risk_event_portfolio", "portfolio_id"),
        Index("ix_risk_event_type_severity", "event_type", "severity"),
    )
