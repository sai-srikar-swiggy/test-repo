"""
Example strategy: Dual Moving Average Crossover.

Parameters:
  fast  (int): Fast SMA period. Default 20.
  slow  (int): Slow SMA period. Default 50.

Entry:  Buy when fast SMA crosses above slow SMA.
Exit:   Sell when fast SMA crosses below slow SMA.

This is an illustrative example — not a profitable strategy recommendation.
"""

from app.services.backtesting.engine import BaseStrategy
from app.services.backtesting.events import MarketEvent


class MovingAverageCross(BaseStrategy):
    def __init__(self, parameters=None):
        super().__init__(parameters)
        self.fast = int(self.parameters.get("fast", 20))
        self.slow = int(self.parameters.get("slow", 50))
        self._in_position: set[str] = set()

    def on_bar(self, event: MarketEvent) -> None:
        bars = self.get_bars(event.symbol)
        if len(bars) < self.slow + 1:
            return

        close = bars["close"]
        fast_ma = close.tail(self.fast).mean()
        slow_ma = close.tail(self.slow).mean()
        prev_fast = close.tail(self.fast + 1).head(self.fast).mean()
        prev_slow = close.tail(self.slow + 1).head(self.slow).mean()

        in_pos = event.symbol in self._in_position

        # Golden cross
        if prev_fast <= prev_slow and fast_ma > slow_ma and not in_pos:
            self.signal(event.symbol, "LONG", strength=1.0)
            self._in_position.add(event.symbol)

        # Death cross
        elif prev_fast >= prev_slow and fast_ma < slow_ma and in_pos:
            self.signal(event.symbol, "FLAT")
            self._in_position.discard(event.symbol)
