import enum

from sqlalchemy import Boolean, Enum, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class LogLevel(str, enum.Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class AlertChannel(str, enum.Enum):
    TELEGRAM = "telegram"
    EMAIL = "email"
    DASHBOARD = "dashboard"


class AlertSeverity(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class SystemLog(Base):
    """Structured system log entry persisted to database."""

    __tablename__ = "system_logs"

    level: Mapped[LogLevel] = mapped_column(Enum(LogLevel), nullable=False)
    service: Mapped[str] = mapped_column(String(100), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    error_type: Mapped[str | None] = mapped_column(String(200))
    traceback: Mapped[str | None] = mapped_column(Text)
    context: Mapped[dict | None] = mapped_column(JSONB)
    portfolio_id: Mapped[str | None] = mapped_column(String(36))
    strategy_id: Mapped[str | None] = mapped_column(String(36))

    __table_args__ = (
        Index("ix_system_log_level_service", "level", "service"),
        Index("ix_system_log_portfolio", "portfolio_id"),
    )


class Alert(Base):
    """Outbound alert dispatched to notification channels."""

    __tablename__ = "alerts"

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[AlertSeverity] = mapped_column(Enum(AlertSeverity), nullable=False)
    channel: Mapped[AlertChannel] = mapped_column(Enum(AlertChannel), nullable=False)
    is_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    sent_error: Mapped[str | None] = mapped_column(Text)
    portfolio_id: Mapped[str | None] = mapped_column(String(36))
    context: Mapped[dict | None] = mapped_column(JSONB)

    __table_args__ = (
        Index("ix_alert_sent", "is_sent"),
        Index("ix_alert_severity", "severity"),
    )
