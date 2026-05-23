from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.portfolio import PortfolioMode, TransactionType


class PortfolioCreate(BaseModel):
    name: str = Field(..., max_length=100)
    mode: PortfolioMode
    initial_capital: float = Field(..., gt=0)
    broker: str | None = None
    description: str | None = None


class PortfolioUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    is_active: bool | None = None


class PortfolioRead(BaseModel):
    id: UUID
    name: str
    mode: PortfolioMode
    initial_capital: float
    current_capital: float
    broker: str | None
    description: str | None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class PortfolioSummary(BaseModel):
    id: UUID
    name: str
    mode: PortfolioMode
    initial_capital: float
    current_capital: float
    total_pnl: float
    total_pnl_pct: float
    open_positions: int
    is_active: bool


class PositionRead(BaseModel):
    id: UUID
    portfolio_id: UUID
    instrument_id: str
    symbol: str
    exchange: str
    quantity: float
    avg_buy_price: float
    current_price: float
    market_value: float
    cost_basis: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    realized_pnl: float
    is_open: bool
    last_updated: datetime | None

    model_config = {"from_attributes": True}


class TransactionRead(BaseModel):
    id: UUID
    portfolio_id: UUID
    transaction_type: TransactionType
    amount: float
    description: str | None
    reference_id: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CapitalAllocation(BaseModel):
    portfolio_id: UUID
    total_capital: float
    deployed_capital: float
    available_capital: float
    deployment_pct: float
    positions: list[PositionRead]
