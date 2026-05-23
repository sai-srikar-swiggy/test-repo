from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.backtests import BacktestStatus


class BacktestRunRequest(BaseModel):
    strategy_name: str = Field(..., max_length=100)
    strategy_id: str | None = None
    start_date: datetime
    end_date: datetime
    initial_capital: float = Field(default=1_000_000.0, gt=0)
    symbols: list[str] = Field(..., min_length=1)
    timeframe: str = "1d"
    parameters: dict = Field(default_factory=dict)
    commission_pct: float = Field(default=0.0003, ge=0)
    slippage_pct: float = Field(default=0.0005, ge=0)
    stt_pct: float = Field(default=0.001, ge=0)


class BacktestRunRead(BaseModel):
    id: UUID
    strategy_name: str
    strategy_id: str | None
    status: BacktestStatus
    start_date: datetime
    end_date: datetime
    initial_capital: float
    parameters: dict
    symbols: list | None
    timeframe: str
    commission_pct: float
    slippage_pct: float

    # Results
    final_capital: float | None
    total_return_pct: float | None
    cagr: float | None
    sharpe_ratio: float | None
    sortino_ratio: float | None
    max_drawdown_pct: float | None
    win_rate: float | None
    profit_factor: float | None
    total_trades: int | None
    winning_trades: int | None
    losing_trades: int | None
    avg_win: float | None
    avg_loss: float | None
    exposure_pct: float | None
    annualized_volatility: float | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class BacktestTradeRead(BaseModel):
    id: UUID
    symbol: str
    side: str
    entry_time: datetime
    exit_time: datetime | None
    entry_price: float
    exit_price: float | None
    quantity: float
    gross_pnl: float | None
    commission: float
    net_pnl: float | None
    pnl_pct: float | None
    holding_periods: int | None
    is_open: bool

    model_config = {"from_attributes": True}


class BacktestEquityCurve(BaseModel):
    backtest_id: UUID
    equity_curve: list[dict]  # [{ts, equity, drawdown}, ...]
    drawdown_curve: list[dict] | None


class ParameterSweepRequest(BaseModel):
    """Walk-forward / parameter sweep configuration."""
    strategy_name: str
    base_parameters: dict
    param_grid: dict[str, list]  # {"fast_ma": [5,10,20], "slow_ma": [50,100]}
    start_date: datetime
    end_date: datetime
    initial_capital: float = 1_000_000.0
    symbols: list[str]
    timeframe: str = "1d"
    n_jobs: int = Field(default=4, ge=1, le=16)
