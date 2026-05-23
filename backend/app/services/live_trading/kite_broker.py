"""
Zerodha Kite Connect live broker integration.
Handles order placement, cancellation, and position reconciliation.
"""

import asyncio
from datetime import datetime, timezone

from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings
from app.core.logging import get_logger
from app.core.exceptions import BrokerConnectionError, OrderRejectedError

logger = get_logger(__name__)


class KiteBroker:
    """
    Thin async wrapper around the synchronous Kite Connect SDK.
    All blocking calls are run in an executor to avoid blocking the event loop.
    """

    def __init__(self) -> None:
        self._kite = None

    def _get_kite(self):
        if self._kite is None:
            if not settings.kite_api_key:
                raise BrokerConnectionError("kite")
            from kiteconnect import KiteConnect
            kite = KiteConnect(api_key=settings.kite_api_key)
            if settings.kite_access_token:
                kite.set_access_token(settings.kite_access_token)
            self._kite = kite
        return self._kite

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=5), reraise=True)
    async def place_order(
        self,
        symbol: str,
        exchange: str,
        side: str,        # "BUY" or "SELL"
        order_type: str,  # "MARKET", "LIMIT", "SL"
        quantity: int,
        price: float | None = None,
        trigger_price: float | None = None,
        product: str = "CNC",
        tag: str | None = None,
    ) -> str:
        """Returns the broker order ID."""
        kite = self._get_kite()
        loop = asyncio.get_event_loop()

        kite_side = kite.TRANSACTION_TYPE_BUY if side == "BUY" else kite.TRANSACTION_TYPE_SELL
        kite_order_type = {
            "MARKET": kite.ORDER_TYPE_MARKET,
            "LIMIT": kite.ORDER_TYPE_LIMIT,
            "SL": kite.ORDER_TYPE_SL,
            "SL_LIMIT": kite.ORDER_TYPE_SLM,
        }.get(order_type, kite.ORDER_TYPE_MARKET)

        kite_product = {
            "CNC": kite.PRODUCT_CNC,
            "MIS": kite.PRODUCT_MIS,
            "NRML": kite.PRODUCT_NRML,
        }.get(product, kite.PRODUCT_CNC)

        kwargs: dict = dict(
            variety=kite.VARIETY_REGULAR,
            exchange=exchange,
            tradingsymbol=symbol,
            transaction_type=kite_side,
            quantity=quantity,
            product=kite_product,
            order_type=kite_order_type,
        )
        if price is not None:
            kwargs["price"] = price
        if trigger_price is not None:
            kwargs["trigger_price"] = trigger_price
        if tag:
            kwargs["tag"] = tag

        logger.info("Placing live order", symbol=symbol, side=side, qty=quantity)

        try:
            order_id = await loop.run_in_executor(None, lambda: kite.place_order(**kwargs))
            logger.info("Order placed", broker_order_id=order_id, symbol=symbol)
            return str(order_id)
        except Exception as e:
            logger.error("Order placement failed", symbol=symbol, error=str(e))
            raise OrderRejectedError(str(e))

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(min=1, max=3), reraise=True)
    async def cancel_order(self, broker_order_id: str) -> bool:
        kite = self._get_kite()
        loop = asyncio.get_event_loop()
        try:
            await loop.run_in_executor(
                None,
                lambda: kite.cancel_order(
                    variety=kite.VARIETY_REGULAR,
                    order_id=broker_order_id,
                ),
            )
            logger.info("Order cancelled", broker_order_id=broker_order_id)
            return True
        except Exception as e:
            logger.error("Cancel failed", broker_order_id=broker_order_id, error=str(e))
            return False

    async def get_positions(self) -> list[dict]:
        kite = self._get_kite()
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, kite.positions)
        return result.get("net", [])

    async def get_orders(self) -> list[dict]:
        kite = self._get_kite()
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, kite.orders)

    async def get_holdings(self) -> list[dict]:
        kite = self._get_kite()
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, kite.holdings)

    async def get_margins(self) -> dict:
        kite = self._get_kite()
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, kite.margins)

    async def is_healthy(self) -> bool:
        try:
            kite = self._get_kite()
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, kite.profile)
            return True
        except Exception:
            return False
