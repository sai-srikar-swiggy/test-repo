from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse


# ── Base ──────────────────────────────────────────────────────────────────────

class TradingTerminalError(Exception):
    """Base exception for all platform errors."""

    def __init__(self, message: str, code: str = "INTERNAL_ERROR") -> None:
        self.message = message
        self.code = code
        super().__init__(message)


# ── Market data ───────────────────────────────────────────────────────────────

class MarketDataError(TradingTerminalError):
    pass


class DataProviderUnavailableError(MarketDataError):
    def __init__(self, provider: str) -> None:
        super().__init__(f"Data provider '{provider}' is unavailable", "PROVIDER_UNAVAILABLE")


class InstrumentNotFoundError(MarketDataError):
    def __init__(self, symbol: str) -> None:
        super().__init__(f"Instrument '{symbol}' not found", "INSTRUMENT_NOT_FOUND")


class DataValidationError(MarketDataError):
    def __init__(self, detail: str) -> None:
        super().__init__(f"Data validation failed: {detail}", "DATA_VALIDATION_ERROR")


# ── Trading ───────────────────────────────────────────────────────────────────

class TradingError(TradingTerminalError):
    pass


class OrderError(TradingError):
    pass


class OrderRejectedError(OrderError):
    def __init__(self, reason: str) -> None:
        super().__init__(f"Order rejected: {reason}", "ORDER_REJECTED")


class InsufficientFundsError(OrderError):
    def __init__(self, required: float, available: float) -> None:
        super().__init__(
            f"Insufficient funds: required ₹{required:.2f}, available ₹{available:.2f}",
            "INSUFFICIENT_FUNDS",
        )


class PositionNotFoundError(TradingError):
    def __init__(self, symbol: str) -> None:
        super().__init__(f"No open position for '{symbol}'", "POSITION_NOT_FOUND")


class BrokerConnectionError(TradingError):
    def __init__(self, broker: str) -> None:
        super().__init__(f"Cannot connect to broker '{broker}'", "BROKER_CONNECTION_ERROR")


# ── Risk ──────────────────────────────────────────────────────────────────────

class RiskError(TradingTerminalError):
    pass


class RiskLimitBreachError(RiskError):
    def __init__(self, limit_type: str, current: float, limit: float) -> None:
        super().__init__(
            f"Risk limit breached [{limit_type}]: current={current:.2f}, limit={limit:.2f}",
            "RISK_LIMIT_BREACH",
        )


class KillSwitchActiveError(RiskError):
    def __init__(self) -> None:
        super().__init__("Kill switch is active – all trading halted", "KILL_SWITCH_ACTIVE")


# ── Backtesting ───────────────────────────────────────────────────────────────

class BacktestError(TradingTerminalError):
    pass


class BacktestNotFoundError(BacktestError):
    def __init__(self, backtest_id: str) -> None:
        super().__init__(f"Backtest '{backtest_id}' not found", "BACKTEST_NOT_FOUND")


class InsufficientDataError(BacktestError):
    def __init__(self, symbol: str, required: int, available: int) -> None:
        super().__init__(
            f"Insufficient data for '{symbol}': required {required} bars, available {available}",
            "INSUFFICIENT_DATA",
        )


# ── General ───────────────────────────────────────────────────────────────────

class NotFoundError(TradingTerminalError):
    def __init__(self, resource: str, id: str) -> None:
        super().__init__(f"{resource} '{id}' not found", "NOT_FOUND")


class ConfigurationError(TradingTerminalError):
    def __init__(self, detail: str) -> None:
        super().__init__(f"Configuration error: {detail}", "CONFIGURATION_ERROR")


# ── FastAPI exception handlers ────────────────────────────────────────────────

async def trading_terminal_exception_handler(
    request: Request, exc: TradingTerminalError
) -> JSONResponse:
    status_map = {
        "NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "INSTRUMENT_NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "BACKTEST_NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "ORDER_REJECTED": status.HTTP_422_UNPROCESSABLE_ENTITY,
        "INSUFFICIENT_FUNDS": status.HTTP_422_UNPROCESSABLE_ENTITY,
        "RISK_LIMIT_BREACH": status.HTTP_422_UNPROCESSABLE_ENTITY,
        "KILL_SWITCH_ACTIVE": status.HTTP_503_SERVICE_UNAVAILABLE,
        "DATA_VALIDATION_ERROR": status.HTTP_422_UNPROCESSABLE_ENTITY,
        "CONFIGURATION_ERROR": status.HTTP_500_INTERNAL_SERVER_ERROR,
    }
    http_status = status_map.get(exc.code, status.HTTP_500_INTERNAL_SERVER_ERROR)
    return JSONResponse(
        status_code=http_status,
        content={"error": exc.code, "message": exc.message},
    )


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "INTERNAL_ERROR", "message": "An unexpected error occurred."},
    )
