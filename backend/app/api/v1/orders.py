from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.core.dependencies import DBSession
from app.models.orders import Order, OrderStatus, Trade
from app.models.portfolio import Portfolio, PortfolioMode
from app.schemas.orders import OrderCreate, OrderRead, TradeRead
from app.services.paper_trading.engine import PaperTradingEngine
from app.services.live_trading.engine import LiveTradingEngine

router = APIRouter()


@router.post("", response_model=OrderRead, summary="Place an order (paper or live based on portfolio mode)")
async def place_order(db: DBSession, payload: OrderCreate):
    # Resolve portfolio to determine mode
    stmt = select(Portfolio).where(Portfolio.id == str(payload.portfolio_id))
    result = await db.execute(stmt)
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    # For now, use the last known price from payload; in live we'd fetch from broker
    current_price = payload.price or 0.0
    if current_price <= 0:
        raise HTTPException(status_code=422, detail="current_price must be provided for order sizing")

    if portfolio.mode == PortfolioMode.PAPER:
        engine = PaperTradingEngine(db, str(portfolio.id))
        order = await engine.submit_order(payload, current_price)
    elif portfolio.mode == PortfolioMode.LIVE:
        engine = LiveTradingEngine(db, str(portfolio.id))
        order = await engine.submit_order(payload, current_price)
    else:
        raise HTTPException(status_code=400, detail="Orders are only supported for paper/live portfolios")

    return order


@router.get("", response_model=list[OrderRead])
async def list_orders(
    db: DBSession,
    portfolio_id: UUID | None = None,
    status: OrderStatus | None = None,
    limit: int = Query(default=100, le=1000),
):
    stmt = select(Order).order_by(Order.created_at.desc()).limit(limit)
    if portfolio_id:
        stmt = stmt.where(Order.portfolio_id == str(portfolio_id))
    if status:
        stmt = stmt.where(Order.status == status)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{order_id}", response_model=OrderRead)
async def get_order(db: DBSession, order_id: UUID):
    result = await db.execute(select(Order).where(Order.id == str(order_id)))
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.get("/{order_id}/trades", response_model=list[TradeRead])
async def get_order_trades(db: DBSession, order_id: UUID):
    result = await db.execute(select(Trade).where(Trade.order_id == str(order_id)))
    return result.scalars().all()
