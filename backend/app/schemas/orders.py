from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.orders import OrderSide, OrderStatus, OrderType, ProductType


class OrderCreate(BaseModel):
    portfolio_id: UUID
    symbol: str = Field(..., max_length=50)
    exchange: str = "NSE"
    side: OrderSide
    order_type: OrderType
    quantity: float = Field(..., gt=0)
    price: float | None = Field(None, gt=0)
    trigger_price: float | None = Field(None, gt=0)
    product_type: ProductType = ProductType.CNC
    strategy_id: str | None = None
    tag: str | None = None


class OrderRead(BaseModel):
    id: UUID
    portfolio_id: UUID
    strategy_id: str | None
    symbol: str
    exchange: str
    order_type: OrderType
    side: OrderSide
    product_type: ProductType
    status: OrderStatus
    quantity: float
    filled_quantity: float
    remaining_quantity: float
    price: float | None
    trigger_price: float | None
    average_price: float | None
    broker_order_id: str | None
    rejection_reason: str | None
    tag: str | None
    placed_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class TradeRead(BaseModel):
    id: UUID
    order_id: UUID
    symbol: str
    fill_price: float
    fill_quantity: float
    commission: float
    stt: float
    other_charges: float
    total_cost: float
    pnl: float | None
    filled_at: datetime

    model_config = {"from_attributes": True}


class OrderCancelRequest(BaseModel):
    order_id: UUID
    reason: str | None = None
