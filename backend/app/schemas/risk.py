from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.risk import RiskEventType, RiskSeverity


class RiskConfigRead(BaseModel):
    id: UUID
    portfolio_id: UUID
    max_position_size_pct: float
    max_single_trade_pct: float
    default_risk_per_trade_pct: float
    max_daily_drawdown_pct: float
    max_total_drawdown_pct: float
    max_portfolio_exposure_pct: float
    max_sector_exposure_pct: float
    max_single_stock_exposure_pct: float
    use_volatility_sizing: bool
    volatility_lookback_days: int
    target_portfolio_volatility_pct: float | None
    kill_switch_active: bool
    kill_switch_reason: str | None
    auto_kill_on_daily_loss: bool
    max_orders_per_day: int

    model_config = {"from_attributes": True}


class RiskConfigUpdate(BaseModel):
    max_position_size_pct: float | None = Field(None, gt=0, le=100)
    max_single_trade_pct: float | None = Field(None, gt=0, le=100)
    default_risk_per_trade_pct: float | None = Field(None, gt=0, le=100)
    max_daily_drawdown_pct: float | None = Field(None, gt=0, le=100)
    max_total_drawdown_pct: float | None = Field(None, gt=0, le=100)
    max_portfolio_exposure_pct: float | None = Field(None, gt=0, le=100)
    use_volatility_sizing: bool | None = None
    volatility_lookback_days: int | None = Field(None, ge=5, le=252)
    auto_kill_on_daily_loss: bool | None = None
    max_orders_per_day: int | None = Field(None, ge=1, le=200)


class KillSwitchToggle(BaseModel):
    activate: bool
    reason: str | None = None


class RiskEventRead(BaseModel):
    id: UUID
    portfolio_id: str
    event_type: RiskEventType
    severity: RiskSeverity
    message: str
    details: dict | None
    is_resolved: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class RiskSnapshot(BaseModel):
    """Current live risk state for a portfolio."""
    portfolio_id: UUID
    current_capital: float
    deployed_capital: float
    deployment_pct: float
    daily_pnl: float
    daily_pnl_pct: float
    total_pnl: float
    total_pnl_pct: float
    max_drawdown_pct: float
    kill_switch_active: bool
    active_positions: int
    breach_warnings: list[str]
    position_breakdown: list[dict]
