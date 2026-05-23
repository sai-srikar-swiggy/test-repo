from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import ORJSONResponse

from app.config import settings
from app.core.logging import setup_logging, get_logger
from app.core.exceptions import (
    TradingTerminalError,
    trading_terminal_exception_handler,
    generic_exception_handler,
)
from app.database import create_tables
from app.api.v1.router import api_router
from app.websockets.manager import ws_manager

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    logger.info("Starting Trading Terminal", version=settings.app_version, env=settings.app_env)

    # Ensure all tables exist (Alembic handles migrations in production)
    if settings.is_development:
        await create_tables()
        logger.info("Database tables verified")

    await ws_manager.start()
    logger.info("WebSocket manager started")

    yield

    await ws_manager.stop()
    logger.info("Trading Terminal shutdown complete")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Retail quantitative trading research and execution platform",
    docs_url="/docs" if not settings.is_production else None,
    redoc_url="/redoc" if not settings.is_production else None,
    default_response_class=ORJSONResponse,
    lifespan=lifespan,
)

# ── Middleware ────────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# ── Exception handlers ────────────────────────────────────────────────────────

app.add_exception_handler(TradingTerminalError, trading_terminal_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# ── Routes ────────────────────────────────────────────────────────────────────

app.include_router(api_router, prefix="/api/v1")

# WebSocket routes registered in ws_manager
from app.websockets.handlers import register_websocket_routes  # noqa: E402
register_websocket_routes(app)


@app.get("/health", tags=["system"], include_in_schema=False)
async def health_check():
    return {"status": "ok", "version": settings.app_version, "env": settings.app_env}


@app.get("/", include_in_schema=False)
async def root():
    return {"message": f"{settings.app_name} API", "docs": "/docs"}
