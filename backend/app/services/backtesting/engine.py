"""
Event-driven backtesting engine.

Architecture:
  1. Feed historical bars one at a time via a queue.
  2. Strategy consumes MarketEvents → emits SignalEvents.
  3. Engine converts SignalEvents → OrderEvents with position sizing.
  4. SimulatedBroker fills OrderEvents → FillEvents.
  5. Portfolio processes FillEvents to update cash/positions.
  6. At the end, compute_metrics() calculates all performance stats.

Usage:
  Subclass BaseStrategy and pass it to BacktestEngine.run().
"""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from datetime import datetime
from queue import Queue
from typing import TYPE_CHECKING

import pandas as pd

from app.core.logging import get_logger
from app.services.backtesting.broker_sim import BrokerConfig, SimulatedBroker
from app.services.backtesting.events import (
    EventType, FillEvent, MarketEvent, OrderEvent, SignalEvent,
)
from app.services.backtesting.metrics import compute_metrics
from app.services.backtesting.portfolio import BacktestPortfolio

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)


class BaseStrategy(ABC):
    """
    Override on_bar() to generate signals.
    self.bars contains the history of bars seen so far (dict[symbol → DataFrame]).
    """

    def __init__(self, parameters: dict | None = None) -> None:
        self.parameters: dict = parameters or {}
        self.bars: dict[str, pd.DataFrame] = {}
        self._signals: Queue[SignalEvent] = Queue()

    def _on_market_event(self, event: MarketEvent) -> None:
        # Append to history
        row = pd.DataFrame([{
            "timestamp": event.timestamp,
            "open": event.open, "high": event.high,
            "low": event.low, "close": event.close,
            "volume": event.volume,
        }])
        if event.symbol in self.bars:
            self.bars[event.symbol] = pd.concat(
                [self.bars[event.symbol], row], ignore_index=True
            )
        else:
            self.bars[event.symbol] = row

        self.on_bar(event)

    @abstractmethod
    def on_bar(self, event: MarketEvent) -> None:
        """Called on every new bar. Call self.signal() to emit signals."""
        ...

    def signal(
        self,
        symbol: str,
        direction: str,
        strength: float = 1.0,
        stop_loss: float | None = None,
        target_price: float | None = None,
    ) -> None:
        self._signals.put(SignalEvent(
            timestamp=datetime.utcnow(),
            symbol=symbol,
            direction=direction,
            strength=strength,
            stop_loss=stop_loss,
            target_price=target_price,
        ))

    def get_bars(self, symbol: str, n: int = 0) -> pd.DataFrame:
        df = self.bars.get(symbol, pd.DataFrame())
        return df.tail(n) if n > 0 else df


class BacktestEngine:
    """
    Main event-driven backtesting loop.
    Accepts a dict of {symbol: OHLCV DataFrame} and a strategy instance.
    """

    def __init__(
        self,
        strategy: BaseStrategy,
        data: dict[str, pd.DataFrame],
        initial_capital: float = 1_000_000.0,
        commission_pct: float = 0.0003,
        slippage_pct: float = 0.0005,
        stt_pct: float = 0.001,
        position_size_pct: float = 0.05,  # 5% of portfolio per position
    ) -> None:
        self.strategy = strategy
        self.data = data
        self.initial_capital = initial_capital
        self.position_size_pct = position_size_pct

        broker_config = BrokerConfig(
            commission_pct=commission_pct,
            slippage_pct=slippage_pct,
            stt_pct=stt_pct,
        )
        self.broker = SimulatedBroker(broker_config)
        self.portfolio = BacktestPortfolio(initial_capital)
        self.pending_orders: list[OrderEvent] = []

    def run(self) -> dict:
        """Execute the full backtest synchronously. Returns results dict."""
        logger.info("Backtesting started", symbols=list(self.data.keys()))

        all_bars = self._build_event_stream()
        start_date = all_bars[0].timestamp if all_bars else datetime.utcnow()
        end_date = all_bars[-1].timestamp if all_bars else datetime.utcnow()

        for bar in all_bars:
            self._process_pending_orders(bar)
            self.strategy._on_market_event(bar)

            while not self.strategy._signals.empty():
                signal = self.strategy._signals.get()
                order = self._signal_to_order(signal, bar)
                if order:
                    self.pending_orders.append(order)

            self.portfolio.update_prices({bar.symbol: bar.close})
            self.portfolio.record_equity(bar.timestamp)

        # Close all open positions at last bar close
        self._close_all_positions(all_bars[-1] if all_bars else None)

        metrics = compute_metrics(
            self.portfolio.equity_curve,
            self.portfolio.trade_log,
            self.initial_capital,
            start_date,
            end_date,
        )

        logger.info(
            "Backtest complete",
            trades=metrics["total_trades"],
            cagr=metrics["cagr"],
            sharpe=metrics["sharpe_ratio"],
            max_dd=metrics["max_drawdown_pct"],
        )

        return {
            "metrics": metrics,
            "equity_curve": self.portfolio.equity_curve,
            "trade_log": self.portfolio.trade_log,
        }

    def _build_event_stream(self) -> list[MarketEvent]:
        """Merge all symbol bar data into a single time-ordered event stream."""
        events: list[MarketEvent] = []
        for symbol, df in self.data.items():
            for _, row in df.iterrows():
                ts = row["timestamp"]
                if hasattr(ts, "to_pydatetime"):
                    ts = ts.to_pydatetime()
                events.append(MarketEvent(
                    timestamp=ts,
                    symbol=symbol,
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=int(row.get("volume", 0)),
                ))
        events.sort(key=lambda e: e.timestamp)
        return events

    def _process_pending_orders(self, bar: MarketEvent) -> None:
        """Try to fill any pending orders against the current bar."""
        remaining = []
        for order in self.pending_orders:
            if order.symbol != bar.symbol:
                remaining.append(order)
                continue

            fill = self.broker.execute_order(
                order, bar.open, bar.high, bar.low, bar.timestamp
            )
            if fill:
                self.portfolio.process_fill(fill)
            else:
                remaining.append(order)  # Re-queue for next bar

        self.pending_orders = remaining

    def _signal_to_order(self, signal: SignalEvent, bar: MarketEvent) -> OrderEvent | None:
        """Convert a signal to an order with fixed-fraction position sizing."""
        equity = self.portfolio.equity
        current_qty = self.portfolio.get_position_size(signal.symbol)

        if signal.direction == "FLAT":
            if current_qty > 0:
                return OrderEvent(
                    timestamp=signal.timestamp,
                    symbol=signal.symbol,
                    order_type="MARKET",
                    side="SELL",
                    quantity=current_qty,
                )
            return None

        if signal.direction == "LONG" and current_qty == 0:
            target_value = equity * self.position_size_pct * signal.strength
            quantity = target_value / bar.close
            if quantity < 1:
                return None
            quantity = max(1.0, round(quantity))
            if target_value + (self.portfolio.total_commission) > self.portfolio.cash:
                return None  # Not enough cash
            return OrderEvent(
                timestamp=signal.timestamp,
                symbol=signal.symbol,
                order_type="MARKET",
                side="BUY",
                quantity=quantity,
            )

        return None  # No action for SHORT signals in long-only mode

    def _close_all_positions(self, last_bar: MarketEvent | None) -> None:
        if not last_bar or not self.portfolio.positions:
            return
        for symbol, pos in list(self.portfolio.positions.items()):
            fill = FillEvent(
                timestamp=last_bar.timestamp,
                symbol=symbol,
                side="SELL",
                quantity=pos.quantity,
                fill_price=pos.current_price,
                commission=pos.quantity * pos.current_price * 0.0003,
            )
            self.portfolio.process_fill(fill)
