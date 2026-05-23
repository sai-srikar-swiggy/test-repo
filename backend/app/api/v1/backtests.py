from uuid import UUID

from fastapi import APIRouter, HTTPException, status, BackgroundTasks
from sqlalchemy import select

from app.core.dependencies import DBSession
from app.models.backtests import BacktestRun, BacktestStatus, BacktestTrade
from app.schemas.backtests import (
    BacktestEquityCurve, BacktestRunRead, BacktestRunRequest,
    BacktestTradeRead, ParameterSweepRequest,
)
from app.workers.backtest_worker import run_backtest_task, run_parameter_sweep_task

router = APIRouter()


@router.post("", response_model=BacktestRunRead, status_code=status.HTTP_202_ACCEPTED)
async def create_backtest(
    db: DBSession,
    background_tasks: BackgroundTasks,
    payload: BacktestRunRequest,
):
    """Create and enqueue a backtest. Results are populated asynchronously."""
    run = BacktestRun(
        strategy_name=payload.strategy_name,
        strategy_id=payload.strategy_id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        initial_capital=payload.initial_capital,
        parameters=payload.parameters,
        symbols=payload.symbols,
        timeframe=payload.timeframe,
        commission_pct=payload.commission_pct,
        slippage_pct=payload.slippage_pct,
        stt_pct=payload.stt_pct,
        status=BacktestStatus.PENDING,
    )
    db.add(run)
    await db.flush()

    # Enqueue Celery task
    run_backtest_task.delay(str(run.id), payload.model_dump(mode="json"))

    return run


@router.get("", response_model=list[BacktestRunRead])
async def list_backtests(db: DBSession, limit: int = 50):
    stmt = select(BacktestRun).order_by(BacktestRun.created_at.desc()).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{backtest_id}", response_model=BacktestRunRead)
async def get_backtest(db: DBSession, backtest_id: UUID):
    result = await db.execute(select(BacktestRun).where(BacktestRun.id == str(backtest_id)))
    bt = result.scalar_one_or_none()
    if not bt:
        raise HTTPException(status_code=404, detail="Backtest not found")
    return bt


@router.get("/{backtest_id}/trades", response_model=list[BacktestTradeRead])
async def get_backtest_trades(db: DBSession, backtest_id: UUID, limit: int = 500):
    stmt = (
        select(BacktestTrade)
        .where(BacktestTrade.backtest_id == str(backtest_id))
        .order_by(BacktestTrade.entry_time)
        .limit(limit)
    )
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{backtest_id}/equity-curve", response_model=BacktestEquityCurve)
async def get_equity_curve(db: DBSession, backtest_id: UUID):
    result = await db.execute(select(BacktestRun).where(BacktestRun.id == str(backtest_id)))
    bt = result.scalar_one_or_none()
    if not bt:
        raise HTTPException(status_code=404, detail="Backtest not found")
    return BacktestEquityCurve(
        backtest_id=backtest_id,
        equity_curve=bt.equity_curve or [],
        drawdown_curve=bt.drawdown_curve,
    )


@router.delete("/{backtest_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_backtest(db: DBSession, backtest_id: UUID):
    result = await db.execute(select(BacktestRun).where(BacktestRun.id == str(backtest_id)))
    bt = result.scalar_one_or_none()
    if not bt:
        raise HTTPException(status_code=404, detail="Backtest not found")
    await db.delete(bt)


@router.post("/parameter-sweep", status_code=status.HTTP_202_ACCEPTED)
async def parameter_sweep(payload: ParameterSweepRequest):
    """Run a parameter grid sweep asynchronously."""
    task = run_parameter_sweep_task.delay(payload.model_dump(mode="json"))
    return {"task_id": task.id, "message": "Parameter sweep queued"}
