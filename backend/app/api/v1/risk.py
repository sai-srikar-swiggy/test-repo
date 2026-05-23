from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.core.dependencies import DBSession
from app.models.risk import RiskConfig, RiskEvent, RiskSeverity
from app.models.portfolio import Portfolio, Position
from app.schemas.risk import (
    KillSwitchToggle, RiskConfigRead, RiskConfigUpdate,
    RiskEventRead, RiskSnapshot,
)
from app.services.live_trading.kill_switch import KillSwitch
from app.services.notifications.telegram import TelegramNotifier

router = APIRouter()


@router.get("/{portfolio_id}/config", response_model=RiskConfigRead)
async def get_risk_config(db: DBSession, portfolio_id: UUID):
    result = await db.execute(
        select(RiskConfig).where(RiskConfig.portfolio_id == str(portfolio_id))
    )
    config = result.scalar_one_or_none()
    if not config:
        # Create with defaults
        config = RiskConfig(portfolio_id=str(portfolio_id))
        db.add(config)
        await db.flush()
    return config


@router.patch("/{portfolio_id}/config", response_model=RiskConfigRead)
async def update_risk_config(db: DBSession, portfolio_id: UUID, payload: RiskConfigUpdate):
    result = await db.execute(
        select(RiskConfig).where(RiskConfig.portfolio_id == str(portfolio_id))
    )
    config = result.scalar_one_or_none()
    if not config:
        config = RiskConfig(portfolio_id=str(portfolio_id))
        db.add(config)

    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(config, k, v)
    await db.flush()
    return config


@router.post("/{portfolio_id}/kill-switch", response_model=dict)
async def toggle_kill_switch(db: DBSession, portfolio_id: UUID, payload: KillSwitchToggle):
    ks = KillSwitch(str(portfolio_id))
    if payload.activate:
        await ks.activate(reason=payload.reason or "Manual")
        # Also update DB config
        result = await db.execute(
            select(RiskConfig).where(RiskConfig.portfolio_id == str(portfolio_id))
        )
        config = result.scalar_one_or_none()
        if config:
            config.kill_switch_active = True
            config.kill_switch_reason = payload.reason
        # Send alert
        notifier = TelegramNotifier()
        await notifier.send_kill_switch_alert(str(portfolio_id), payload.reason or "Manual")
        return {"kill_switch": "activated", "reason": payload.reason}
    else:
        await ks.deactivate()
        result = await db.execute(
            select(RiskConfig).where(RiskConfig.portfolio_id == str(portfolio_id))
        )
        config = result.scalar_one_or_none()
        if config:
            config.kill_switch_active = False
            config.kill_switch_reason = None
        return {"kill_switch": "deactivated"}


@router.get("/{portfolio_id}/events", response_model=list[RiskEventRead])
async def get_risk_events(
    db: DBSession,
    portfolio_id: UUID,
    severity: RiskSeverity | None = None,
    limit: int = Query(default=100, le=500),
):
    stmt = (
        select(RiskEvent)
        .where(RiskEvent.portfolio_id == str(portfolio_id))
        .order_by(RiskEvent.created_at.desc())
        .limit(limit)
    )
    if severity:
        stmt = stmt.where(RiskEvent.severity == severity)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{portfolio_id}/snapshot", response_model=RiskSnapshot)
async def get_risk_snapshot(db: DBSession, portfolio_id: UUID):
    portfolio = (await db.execute(
        select(Portfolio).where(Portfolio.id == str(portfolio_id))
    )).scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    config = (await db.execute(
        select(RiskConfig).where(RiskConfig.portfolio_id == str(portfolio_id))
    )).scalar_one_or_none()

    positions_result = await db.execute(
        select(Position).where(Position.portfolio_id == str(portfolio_id), Position.is_open == True)  # noqa: E712
    )
    positions = positions_result.scalars().all()
    deployed = sum(p.quantity * p.current_price for p in positions)
    total_pnl = portfolio.current_capital - portfolio.initial_capital
    max_dd = min(0.0, total_pnl / portfolio.initial_capital * 100)

    warnings = []
    if config:
        if portfolio.current_capital < portfolio.initial_capital * (1 - config.max_daily_drawdown_pct / 100):
            warnings.append(f"Daily drawdown limit ({config.max_daily_drawdown_pct}%) breached")
        if deployed / portfolio.current_capital * 100 > config.max_portfolio_exposure_pct:
            warnings.append(f"Portfolio exposure limit ({config.max_portfolio_exposure_pct}%) breached")

    return RiskSnapshot(
        portfolio_id=portfolio_id,
        current_capital=portfolio.current_capital,
        deployed_capital=deployed,
        deployment_pct=deployed / portfolio.current_capital * 100 if portfolio.current_capital else 0,
        daily_pnl=total_pnl,
        daily_pnl_pct=total_pnl / portfolio.initial_capital * 100,
        total_pnl=total_pnl,
        total_pnl_pct=total_pnl / portfolio.initial_capital * 100,
        max_drawdown_pct=max_dd,
        kill_switch_active=config.kill_switch_active if config else False,
        active_positions=len(positions),
        breach_warnings=warnings,
        position_breakdown=[
            {
                "symbol": p.symbol,
                "qty": p.quantity,
                "value": p.quantity * p.current_price,
                "pct": p.quantity * p.current_price / portfolio.current_capital * 100,
                "unrealized_pnl": p.unrealized_pnl,
            }
            for p in positions
        ],
    )
