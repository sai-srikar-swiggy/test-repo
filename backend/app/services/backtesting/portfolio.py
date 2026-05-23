"""
In-memory portfolio tracker for the backtester.
Tracks cash, positions, and equity over time.
"""

from dataclasses import dataclass, field
from datetime import datetime

from app.services.backtesting.events import FillEvent


@dataclass
class BacktestPosition:
    symbol: str
    quantity: float
    avg_price: float
    entry_time: datetime
    entry_price: float
    commission_paid: float = 0.0
    max_adverse_excursion: float = 0.0   # MAE
    max_favorable_excursion: float = 0.0  # MFE
    current_price: float = 0.0

    @property
    def market_value(self) -> float:
        return self.quantity * self.current_price

    @property
    def cost_basis(self) -> float:
        return self.quantity * self.avg_price

    @property
    def unrealized_pnl(self) -> float:
        return self.market_value - self.cost_basis


class BacktestPortfolio:
    """
    Tracks the simulated portfolio state during a backtest.
    """

    def __init__(self, initial_capital: float) -> None:
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.positions: dict[str, BacktestPosition] = {}
        self.equity_curve: list[dict] = []
        self.trade_log: list[dict] = []
        self.total_commission = 0.0

    @property
    def total_market_value(self) -> float:
        return sum(p.market_value for p in self.positions.values())

    @property
    def equity(self) -> float:
        return self.cash + self.total_market_value

    @property
    def total_pnl(self) -> float:
        return self.equity - self.initial_capital

    def process_fill(self, fill: FillEvent) -> None:
        trade_value = fill.fill_price * fill.quantity
        self.total_commission += fill.commission

        if fill.side == "BUY":
            self.cash -= (trade_value + fill.commission)
            if fill.symbol in self.positions:
                pos = self.positions[fill.symbol]
                total_qty = pos.quantity + fill.quantity
                pos.avg_price = (pos.avg_price * pos.quantity + fill.fill_price * fill.quantity) / total_qty
                pos.quantity = total_qty
            else:
                self.positions[fill.symbol] = BacktestPosition(
                    symbol=fill.symbol,
                    quantity=fill.quantity,
                    avg_price=fill.fill_price,
                    entry_time=fill.timestamp,
                    entry_price=fill.fill_price,
                    commission_paid=fill.commission,
                    current_price=fill.fill_price,
                )

        elif fill.side == "SELL":
            self.cash += (trade_value - fill.commission)
            if fill.symbol not in self.positions:
                return

            pos = self.positions[fill.symbol]
            closed_qty = min(fill.quantity, pos.quantity)
            gross_pnl = (fill.fill_price - pos.avg_price) * closed_qty
            net_pnl = gross_pnl - fill.commission

            self.trade_log.append({
                "symbol": fill.symbol,
                "side": "BUY",  # the entry side
                "entry_time": pos.entry_time,
                "exit_time": fill.timestamp,
                "entry_price": pos.avg_price,
                "exit_price": fill.fill_price,
                "quantity": closed_qty,
                "gross_pnl": gross_pnl,
                "commission": fill.commission,
                "net_pnl": net_pnl,
                "pnl_pct": (gross_pnl / (pos.avg_price * closed_qty)) * 100,
                "mae": pos.max_adverse_excursion,
                "mfe": pos.max_favorable_excursion,
            })

            pos.quantity -= closed_qty
            if pos.quantity <= 1e-8:
                del self.positions[fill.symbol]

    def update_prices(self, prices: dict[str, float]) -> None:
        """Update current prices for open positions; used for MAE/MFE tracking."""
        for symbol, price in prices.items():
            if symbol in self.positions:
                pos = self.positions[symbol]
                pos.current_price = price
                unrealized_pct = (price - pos.entry_price) / pos.entry_price
                pos.max_adverse_excursion = min(pos.max_adverse_excursion, unrealized_pct)
                pos.max_favorable_excursion = max(pos.max_favorable_excursion, unrealized_pct)

    def record_equity(self, timestamp: datetime) -> None:
        self.equity_curve.append({
            "ts": timestamp.isoformat(),
            "equity": round(self.equity, 2),
            "cash": round(self.cash, 2),
            "positions_value": round(self.total_market_value, 2),
        })

    def get_position_size(self, symbol: str) -> float:
        if symbol not in self.positions:
            return 0.0
        return self.positions[symbol].quantity
