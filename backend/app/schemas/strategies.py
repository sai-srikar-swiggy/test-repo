from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.strategies import SignalDirection, StrategyStatus


class StrategyCreate(BaseModel):
    name: str = Field(..., max_length=100)
    description: str | None = None
    version: str = "1.0.0"
    portfolio_id: str | None = None
    parameters: dict = Field(default_factory=dict)
    allowed_symbols: list[str] | None = None
    universe: str | None = None
    timeframe: str | None = None
    is_long_only: bool = True


class StrategyUpdate(BaseModel):
    description: str | None = None
    status: StrategyStatus | None = None
    parameters: dict | None = None
    allowed_symbols: list[str] | None = None
    is_long_only: bool | None = None


class StrategyRead(BaseModel):
    id: UUID
    name: str
    description: str | None
    version: str
    status: StrategyStatus
    portfolio_id: str | None
    parameters: dict
    allowed_symbols: list | None
    universe: str | None
    timeframe: str | None
    is_long_only: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SignalCreate(BaseModel):
    strategy_id: UUID
    instrument_id: str
    symbol: str
    direction: SignalDirection
    strength: float = Field(default=1.0, ge=0.0, le=1.0)
    target_price: float | None = None
    stop_loss: float | None = None
    metadata: dict | None = None


class SignalRead(BaseModel):
    id: UUID
    strategy_id: UUID
    instrument_id: str
    symbol: str
    direction: SignalDirection
    strength: float
    target_price: float | None
    stop_loss: float | None
    metadata: dict | None
    is_processed: bool
    created_at: datetime

    model_config = {"from_attributes": True}
