from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_env: Literal["development", "staging", "production"] = "development"
    app_secret_key: str = "change-me-to-a-long-random-string-32chars"
    app_debug: bool = True
    log_level: str = "INFO"
    app_version: str = "0.1.0"
    app_name: str = "Trading Terminal"

    # Database
    database_url: str = "postgresql+asyncpg://trader:tradingpassword@localhost:5432/trading_terminal"
    postgres_user: str = "trader"
    postgres_password: str = "tradingpassword"
    postgres_db: str = "trading_terminal"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: int = 30
    db_echo: bool = False

    # Redis
    redis_url: str = "redis://:redispassword@localhost:6379/0"
    redis_password: str = "redispassword"
    redis_host: str = "localhost"
    redis_port: int = 6379
    celery_broker_url: str = "redis://:redispassword@localhost:6379/1"
    celery_result_backend: str = "redis://:redispassword@localhost:6379/2"

    # Auth
    access_token_expire_minutes: int = 1440  # 24h
    algorithm: str = "HS256"

    # CORS
    allowed_origins: str = "http://localhost:3000,http://localhost:80"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",")]

    # Zerodha Kite
    kite_api_key: str = ""
    kite_api_secret: str = ""
    kite_access_token: str = ""
    kite_request_token: str = ""

    # Notifications
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    alert_email_to: str = ""

    # Risk defaults
    default_max_position_pct: float = 5.0
    default_max_daily_drawdown_pct: float = 2.0
    default_max_portfolio_exposure_pct: float = 80.0
    default_max_single_trade_pct: float = 2.0

    # Market data
    market_data_source: str = "yfinance"
    historical_data_lookback_days: int = 365

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        valid = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in valid:
            raise ValueError(f"log_level must be one of {valid}")
        return upper

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
