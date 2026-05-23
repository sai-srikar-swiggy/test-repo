from fastapi import APIRouter

from app.api.v1 import market_data, portfolio, orders, strategies, backtests, risk, system

api_router = APIRouter()

api_router.include_router(market_data.router, prefix="/market-data", tags=["Market Data"])
api_router.include_router(portfolio.router, prefix="/portfolios", tags=["Portfolio"])
api_router.include_router(orders.router, prefix="/orders", tags=["Orders"])
api_router.include_router(strategies.router, prefix="/strategies", tags=["Strategies"])
api_router.include_router(backtests.router, prefix="/backtests", tags=["Backtests"])
api_router.include_router(risk.router, prefix="/risk", tags=["Risk"])
api_router.include_router(system.router, prefix="/system", tags=["System"])
