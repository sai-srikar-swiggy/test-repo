from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.dependencies import DBSession
from app.models.portfolio import Portfolio, Position, Transaction
from app.schemas.portfolio import (
    CapitalAllocation, PortfolioCreate, PortfolioRead,
    PortfolioSummary, PortfolioUpdate, PositionRead, TransactionRead,
)

router = APIRouter()


@router.get("", response_model=list[PortfolioSummary])
async def list_portfolios(db: DBSession):
    stmt = select(Portfolio).where(Portfolio.is_active == True)  # noqa: E712
    result = await db.execute(stmt)
    portfolios = result.scalars().all()
    summaries = []
    for p in portfolios:
        stmt_pos = select(Position).where(Position.portfolio_id == str(p.id), Position.is_open == True)  # noqa: E712
        pos_result = await db.execute(stmt_pos)
        positions = pos_result.scalars().all()
        total_pnl = p.current_capital - p.initial_capital
        summaries.append(PortfolioSummary(
            id=p.id,
            name=p.name,
            mode=p.mode,
            initial_capital=p.initial_capital,
            current_capital=p.current_capital,
            total_pnl=total_pnl,
            total_pnl_pct=total_pnl / p.initial_capital * 100,
            open_positions=len(positions),
            is_active=p.is_active,
        ))
    return summaries


@router.post("", response_model=PortfolioRead, status_code=status.HTTP_201_CREATED)
async def create_portfolio(db: DBSession, payload: PortfolioCreate):
    portfolio = Portfolio(
        **payload.model_dump(),
        current_capital=payload.initial_capital,
    )
    db.add(portfolio)
    await db.flush()
    return portfolio


@router.get("/{portfolio_id}", response_model=PortfolioRead)
async def get_portfolio(db: DBSession, portfolio_id: UUID):
    stmt = select(Portfolio).where(Portfolio.id == str(portfolio_id))
    result = await db.execute(stmt)
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    return portfolio


@router.patch("/{portfolio_id}", response_model=PortfolioRead)
async def update_portfolio(db: DBSession, portfolio_id: UUID, payload: PortfolioUpdate):
    stmt = select(Portfolio).where(Portfolio.id == str(portfolio_id))
    result = await db.execute(stmt)
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(portfolio, k, v)
    await db.flush()
    return portfolio


@router.get("/{portfolio_id}/positions", response_model=list[PositionRead])
async def get_positions(db: DBSession, portfolio_id: UUID, open_only: bool = True):
    stmt = select(Position).where(Position.portfolio_id == str(portfolio_id))
    if open_only:
        stmt = stmt.where(Position.is_open == True)  # noqa: E712
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{portfolio_id}/allocation", response_model=CapitalAllocation)
async def get_allocation(db: DBSession, portfolio_id: UUID):
    portfolio = (await db.execute(select(Portfolio).where(Portfolio.id == str(portfolio_id)))).scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    stmt = select(Position).where(Position.portfolio_id == str(portfolio_id), Position.is_open == True)  # noqa: E712
    positions = (await db.execute(stmt)).scalars().all()
    deployed = sum(p.quantity * p.current_price for p in positions)
    return CapitalAllocation(
        portfolio_id=portfolio_id,
        total_capital=portfolio.current_capital,
        deployed_capital=deployed,
        available_capital=portfolio.current_capital - deployed,
        deployment_pct=deployed / portfolio.current_capital * 100 if portfolio.current_capital else 0,
        positions=positions,
    )


@router.get("/{portfolio_id}/transactions", response_model=list[TransactionRead])
async def get_transactions(db: DBSession, portfolio_id: UUID, limit: int = 100):
    stmt = (
        select(Transaction)
        .where(Transaction.portfolio_id == str(portfolio_id))
        .order_by(Transaction.created_at.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    return result.scalars().all()
