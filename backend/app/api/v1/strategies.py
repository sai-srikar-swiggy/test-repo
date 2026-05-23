from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query
from sqlalchemy import select

from app.core.dependencies import DBSession
from app.models.strategies import Strategy, StrategyStatus, Signal
from app.schemas.strategies import (
    SignalCreate, SignalRead, StrategyCreate,
    StrategyRead, StrategyUpdate,
)

router = APIRouter()


@router.get("", response_model=list[StrategyRead])
async def list_strategies(db: DBSession, status: StrategyStatus | None = None):
    stmt = select(Strategy)
    if status:
        stmt = stmt.where(Strategy.status == status)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("", response_model=StrategyRead, status_code=status.HTTP_201_CREATED)
async def create_strategy(db: DBSession, payload: StrategyCreate):
    strategy = Strategy(**payload.model_dump())
    db.add(strategy)
    await db.flush()
    return strategy


@router.get("/{strategy_id}", response_model=StrategyRead)
async def get_strategy(db: DBSession, strategy_id: UUID):
    result = await db.execute(select(Strategy).where(Strategy.id == str(strategy_id)))
    strategy = result.scalar_one_or_none()
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return strategy


@router.patch("/{strategy_id}", response_model=StrategyRead)
async def update_strategy(db: DBSession, strategy_id: UUID, payload: StrategyUpdate):
    result = await db.execute(select(Strategy).where(Strategy.id == str(strategy_id)))
    strategy = result.scalar_one_or_none()
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(strategy, k, v)
    await db.flush()
    return strategy


@router.delete("/{strategy_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_strategy(db: DBSession, strategy_id: UUID):
    result = await db.execute(select(Strategy).where(Strategy.id == str(strategy_id)))
    strategy = result.scalar_one_or_none()
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")
    await db.delete(strategy)


@router.post("/{strategy_id}/signals", response_model=SignalRead, status_code=status.HTTP_201_CREATED)
async def create_signal(db: DBSession, strategy_id: UUID, payload: SignalCreate):
    signal = Signal(**payload.model_dump(), strategy_id=str(strategy_id))
    db.add(signal)
    await db.flush()
    return signal


@router.get("/{strategy_id}/signals", response_model=list[SignalRead])
async def list_signals(
    db: DBSession,
    strategy_id: UUID,
    unprocessed_only: bool = False,
    limit: int = Query(default=50, le=500),
):
    stmt = (
        select(Signal)
        .where(Signal.strategy_id == str(strategy_id))
        .order_by(Signal.created_at.desc())
        .limit(limit)
    )
    if unprocessed_only:
        stmt = stmt.where(Signal.is_processed == False)  # noqa: E712
    result = await db.execute(stmt)
    return result.scalars().all()
