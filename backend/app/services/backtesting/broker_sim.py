"""
Simulated broker for backtesting.
Applies realistic slippage, commission, and STT.
"""

from dataclasses import dataclass, field
from datetime import datetime

from app.services.backtesting.events import FillEvent, OrderEvent


@dataclass
class BrokerConfig:
    commission_pct: float = 0.0003   # 0.03% per side (Zerodha equity delivery)
    slippage_pct: float = 0.0005     # 0.05% market impact
    stt_pct: float = 0.001           # 0.1% on sell side (equity delivery)
    min_commission: float = 0.0      # Minimum commission per order


class SimulatedBroker:
    """
    Fills MARKET orders at next-bar open + slippage.
    Fills LIMIT orders at limit price if bar's high/low is reached.
    """

    def __init__(self, config: BrokerConfig | None = None) -> None:
        self.config = config or BrokerConfig()

    def execute_order(
        self,
        order: OrderEvent,
        bar_open: float,
        bar_high: float,
        bar_low: float,
        timestamp: datetime,
    ) -> FillEvent | None:
        """
        Try to fill an order against the current bar's prices.
        Returns a FillEvent on success, None if the order cannot be filled yet.
        """
        if order.order_type == "MARKET":
            fill_price = self._apply_slippage(bar_open, order.side)
            return self._make_fill(order, fill_price, timestamp)

        if order.order_type == "LIMIT" and order.price is not None:
            if order.side == "BUY" and bar_low <= order.price:
                # Limit buy hit if bar touched or went below limit
                fill_price = min(order.price, bar_open)
                return self._make_fill(order, fill_price, timestamp)
            if order.side == "SELL" and bar_high >= order.price:
                fill_price = max(order.price, bar_open)
                return self._make_fill(order, fill_price, timestamp)

        return None  # Not filled this bar

    def _apply_slippage(self, price: float, side: str) -> float:
        if side == "BUY":
            return price * (1 + self.config.slippage_pct)
        return price * (1 - self.config.slippage_pct)

    def _make_fill(self, order: OrderEvent, fill_price: float, timestamp: datetime) -> FillEvent:
        trade_value = fill_price * order.quantity
        commission = max(
            trade_value * self.config.commission_pct,
            self.config.min_commission,
        )
        stt = trade_value * self.config.stt_pct if order.side == "SELL" else 0.0

        return FillEvent(
            timestamp=timestamp,
            symbol=order.symbol,
            side=order.side,
            quantity=order.quantity,
            fill_price=fill_price,
            commission=commission + stt,
            slippage=abs(fill_price - (fill_price / (1 + self.config.slippage_pct)))
            if order.side == "BUY"
            else abs(fill_price - (fill_price / (1 - self.config.slippage_pct))),
        )
