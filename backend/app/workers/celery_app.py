from celery import Celery
from celery.schedules import crontab

from app.config import settings

celery_app = Celery(
    "trading_terminal",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "app.workers.market_data_worker",
        "app.workers.backtest_worker",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "app.workers.market_data_worker.*": {"queue": "market_data"},
        "app.workers.backtest_worker.*": {"queue": "backtests"},
    },
    beat_schedule={
        # Fetch EOD data for all active instruments daily at 4pm IST
        "fetch-eod-data": {
            "task": "app.workers.market_data_worker.ingest_eod_data",
            "schedule": crontab(hour=16, minute=5),
        },
        # Portfolio health check every 5 minutes during market hours
        "portfolio-health-check": {
            "task": "app.workers.market_data_worker.portfolio_health_check",
            "schedule": crontab(minute="*/5", hour="9-15", day_of_week="1-5"),
        },
    },
)
