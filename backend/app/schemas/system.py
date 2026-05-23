from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.models.system import AlertChannel, AlertSeverity, LogLevel


class SystemLogRead(BaseModel):
    id: UUID
    level: LogLevel
    service: str
    message: str
    error_type: str | None
    context: dict | None
    portfolio_id: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertCreate(BaseModel):
    title: str
    message: str
    severity: AlertSeverity
    channel: AlertChannel
    portfolio_id: str | None = None
    context: dict | None = None


class AlertRead(BaseModel):
    id: UUID
    title: str
    message: str
    severity: AlertSeverity
    channel: AlertChannel
    is_sent: bool
    sent_error: str | None
    portfolio_id: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SystemHealthRead(BaseModel):
    status: str
    version: str
    env: str
    database: str
    redis: str
    celery_workers: int
    uptime_seconds: float
    memory_mb: float
    cpu_pct: float
    active_strategies: int
    open_positions: int
    pending_orders: int


class PaginatedResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list
