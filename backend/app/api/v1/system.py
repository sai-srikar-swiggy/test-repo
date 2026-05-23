import time
from datetime import datetime, timezone

import psutil
import redis.asyncio as aioredis
from fastapi import APIRouter, Query
from sqlalchemy import select, text

from app.config import settings
from app.core.dependencies import DBSession
from app.models.orders import Order, OrderStatus
from app.models.portfolio import Portfolio, Position
from app.models.strategies import Strategy, StrategyStatus
from app.models.system import Alert, AlertSeverity, SystemLog
from app.schemas.system import AlertCreate, AlertRead, SystemHealthRead, SystemLogRead
from app.services.notifications.telegram import TelegramNotifier

router = APIRouter()
_START_TIME = time.time()


@router.get("/health", response_model=SystemHealthRead)
async def health(db: DBSession):
    # DB check
    try:
        await db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:
        db_status = "error"

    # Redis check
    try:
        r = aioredis.from_url(settings.redis_url, decode_responses=True)
        await r.ping()
        await r.aclose()
        redis_status = "ok"
    except Exception:
        redis_status = "error"

    # System metrics
    mem = psutil.virtual_memory()
    cpu = psutil.cpu_percent(interval=None)

    # Active strategies
    strategies_result = await db.execute(
        select(Strategy).where(Strategy.status == StrategyStatus.ACTIVE)
    )
    active_strategies = len(strategies_result.scalars().all())

    # Open positions
    positions_result = await db.execute(
        select(Position).where(Position.is_open == True)  # noqa: E712
    )
    open_positions = len(positions_result.scalars().all())

    # Pending orders
    orders_result = await db.execute(
        select(Order).where(Order.status == OrderStatus.PENDING)
    )
    pending_orders = len(orders_result.scalars().all())

    return SystemHealthRead(
        status="ok" if db_status == "ok" and redis_status == "ok" else "degraded",
        version=settings.app_version,
        env=settings.app_env,
        database=db_status,
        redis=redis_status,
        celery_workers=0,  # Would query Celery inspect in production
        uptime_seconds=time.time() - _START_TIME,
        memory_mb=mem.used / 1024 / 1024,
        cpu_pct=cpu,
        active_strategies=active_strategies,
        open_positions=open_positions,
        pending_orders=pending_orders,
    )


@router.get("/logs", response_model=list[SystemLogRead])
async def get_logs(
    db: DBSession,
    level: str | None = None,
    service: str | None = None,
    limit: int = Query(default=100, le=1000),
):
    stmt = select(SystemLog).order_by(SystemLog.created_at.desc()).limit(limit)
    if level:
        stmt = stmt.where(SystemLog.level == level.upper())
    if service:
        stmt = stmt.where(SystemLog.service == service)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/alerts", response_model=list[AlertRead])
async def get_alerts(
    db: DBSession,
    severity: AlertSeverity | None = None,
    unsent_only: bool = False,
    limit: int = Query(default=50, le=500),
):
    stmt = select(Alert).order_by(Alert.created_at.desc()).limit(limit)
    if severity:
        stmt = stmt.where(Alert.severity == severity)
    if unsent_only:
        stmt = stmt.where(Alert.is_sent == False)  # noqa: E712
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/alerts", response_model=AlertRead)
async def create_alert(db: DBSession, payload: AlertCreate):
    alert = Alert(**payload.model_dump())
    db.add(alert)
    await db.flush()

    # Dispatch Telegram alert
    if payload.channel.value == "telegram":
        notifier = TelegramNotifier()
        sent = await notifier.send(f"*{payload.title}*\n{payload.message}")
        alert.is_sent = sent

    return alert


@router.post("/alerts/test", summary="Send a test notification")
async def test_notification():
    notifier = TelegramNotifier()
    sent = await notifier.send("*Trading Terminal* – Test notification ✅")
    return {"telegram_sent": sent}
