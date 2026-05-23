"""
Example strategy: RSI Mean Reversion.

Parameters:
  rsi_period  (int):   RSI lookback. Default 14.
  oversold    (float): RSI level to enter long. Default 30.
  overbought  (float): RSI level to exit. Default 65.

Entry:  Buy when RSI crosses below oversold threshold.
Exit:   Sell when RSI rises above overbought threshold.

Illustrative example only.
"""

from app.services.backtesting.engine import BaseStrategy
from app.services.backtesting.events import MarketEvent
from app.services.research.factor_utils import rsi as calc_rsi


class RSIMeanReversion(BaseStrategy):
    def __init__(self, parameters=None):
        super().__init__(parameters)
        self.period = int(self.parameters.get("rsi_period", 14))
        self.oversold = float(self.parameters.get("oversold", 30.0))
        self.overbought = float(self.parameters.get("overbought", 65.0))
        self._in_position: set[str] = set()

    def on_bar(self, event: MarketEvent) -> None:
        bars = self.get_bars(event.symbol)
        if len(bars) < self.period + 2:
            return

        rsi_series = calc_rsi(bars["close"], self.period)
        if rsi_series.isna().all():
            return

        current_rsi = rsi_series.iloc[-1]
        prev_rsi = rsi_series.iloc[-2]
        in_pos = event.symbol in self._in_position

        if not in_pos and prev_rsi >= self.oversold and current_rsi < self.oversold:
            self.signal(event.symbol, "LONG", strength=(self.oversold - current_rsi) / self.oversold)
            self._in_position.add(event.symbol)

        elif in_pos and current_rsi > self.overbought:
            self.signal(event.symbol, "FLAT")
            self._in_position.discard(event.symbol)
