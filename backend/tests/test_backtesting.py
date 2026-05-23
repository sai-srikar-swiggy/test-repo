"""Unit tests for the backtesting engine — no DB required."""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta

from app.services.backtesting.engine import BacktestEngine, BaseStrategy
from app.services.backtesting.events import MarketEvent
from app.services.backtesting.metrics import compute_metrics
from app.services.backtesting.broker_sim import BrokerConfig, SimulatedBroker
from app.services.backtesting.portfolio import BacktestPortfolio


# ── Fixtures ──────────────────────────────────────────────────────────────────

def make_ohlcv(n: int = 250, start_price: float = 1000.0, trend: float = 0.001) -> pd.DataFrame:
    """Generate synthetic OHLCV data."""
    rng = np.random.default_rng(42)
    closes = [start_price]
    for _ in range(n - 1):
        closes.append(closes[-1] * (1 + trend + rng.normal(0, 0.01)))
    closes = np.array(closes)
    highs = closes * (1 + abs(rng.normal(0, 0.005, n)))
    lows = closes * (1 - abs(rng.normal(0, 0.005, n)))
    opens = closes * (1 + rng.normal(0, 0.003, n))

    base = datetime(2022, 1, 1, tzinfo=timezone.utc)
    timestamps = [base + timedelta(days=i) for i in range(n)]

    return pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": rng.integers(100_000, 1_000_000, n),
    })


class AlwaysBuyStrategy(BaseStrategy):
    """Buys once on first bar, never sells."""
    _bought = False

    def on_bar(self, event: MarketEvent) -> None:
        if not self._bought:
            self.signal(event.symbol, "LONG")
            self._bought = True


class MovingAverageCrossStrategy(BaseStrategy):
    """Simple 5/20 SMA crossover strategy."""

    def on_bar(self, event: MarketEvent) -> None:
        bars = self.get_bars(event.symbol)
        if len(bars) < 20:
            return

        sma5 = bars["close"].tail(5).mean()
        sma20 = bars["close"].tail(20).mean()
        pos = self.bars.get(event.symbol)

        if sma5 > sma20 and len(bars) > 1:
            prev_sma5 = bars["close"].tail(6).head(5).mean()
            prev_sma20 = bars["close"].tail(21).head(20).mean()
            if prev_sma5 <= prev_sma20:
                self.signal(event.symbol, "LONG")
        elif sma5 < sma20:
            self.signal(event.symbol, "FLAT")


# ── Tests ─────────────────────────────────────────────────────────────────────

class TestBrokerSim:
    def test_market_buy_fills_at_open_plus_slippage(self):
        config = BrokerConfig(slippage_pct=0.001, commission_pct=0.0003)
        broker = SimulatedBroker(config)
        from app.services.backtesting.events import OrderEvent
        order = OrderEvent(symbol="TEST", order_type="MARKET", side="BUY", quantity=10)
        fill = broker.execute_order(order, bar_open=100.0, bar_high=105.0, bar_low=99.0, timestamp=datetime.utcnow())
        assert fill is not None
        assert fill.fill_price == pytest.approx(100.1, rel=1e-3)
        assert fill.commission > 0

    def test_limit_buy_fills_when_low_reaches_price(self):
        from app.services.backtesting.events import OrderEvent
        broker = SimulatedBroker()
        order = OrderEvent(symbol="TEST", order_type="LIMIT", side="BUY", quantity=5, price=98.0)
        # Bar low is 97 — should fill
        fill = broker.execute_order(order, bar_open=101.0, bar_high=102.0, bar_low=97.0, timestamp=datetime.utcnow())
        assert fill is not None
        assert fill.fill_price <= 98.0

    def test_limit_buy_does_not_fill_when_low_above_price(self):
        from app.services.backtesting.events import OrderEvent
        broker = SimulatedBroker()
        order = OrderEvent(symbol="TEST", order_type="LIMIT", side="BUY", quantity=5, price=95.0)
        fill = broker.execute_order(order, bar_open=101.0, bar_high=102.0, bar_low=99.0, timestamp=datetime.utcnow())
        assert fill is None

    def test_sell_applies_stt(self):
        from app.services.backtesting.events import OrderEvent
        config = BrokerConfig(stt_pct=0.001)
        broker = SimulatedBroker(config)
        order = OrderEvent(symbol="TEST", order_type="MARKET", side="SELL", quantity=100)
        fill = broker.execute_order(order, bar_open=200.0, bar_high=205.0, bar_low=198.0, timestamp=datetime.utcnow())
        assert fill is not None
        assert fill.commission > 0  # Includes STT


class TestBacktestPortfolio:
    def test_buy_reduces_cash(self):
        from app.services.backtesting.events import FillEvent
        portfolio = BacktestPortfolio(initial_capital=100_000)
        fill = FillEvent(symbol="TEST", side="BUY", quantity=10, fill_price=1000.0, commission=3.0)
        portfolio.process_fill(fill)
        assert portfolio.cash == pytest.approx(100_000 - 10_000 - 3.0)
        assert "TEST" in portfolio.positions

    def test_sell_records_trade(self):
        from app.services.backtesting.events import FillEvent
        portfolio = BacktestPortfolio(initial_capital=100_000)
        portfolio.process_fill(FillEvent(symbol="X", side="BUY", quantity=10, fill_price=100.0, commission=0.3))
        portfolio.process_fill(FillEvent(symbol="X", side="SELL", quantity=10, fill_price=120.0, commission=0.36))
        assert len(portfolio.trade_log) == 1
        assert portfolio.trade_log[0]["gross_pnl"] == pytest.approx(200.0)

    def test_equity_equals_cash_plus_positions(self):
        from app.services.backtesting.events import FillEvent
        portfolio = BacktestPortfolio(initial_capital=50_000)
        portfolio.process_fill(FillEvent(symbol="Y", side="BUY", quantity=5, fill_price=2000.0, commission=3.0))
        portfolio.update_prices({"Y": 2500.0})
        assert portfolio.equity == pytest.approx(portfolio.cash + 5 * 2500.0, rel=1e-6)


class TestBacktestEngine:
    def test_buy_and_hold_runs_without_error(self):
        data = {"RELIANCE": make_ohlcv(200)}
        strategy = AlwaysBuyStrategy()
        engine = BacktestEngine(strategy=strategy, data=data, initial_capital=500_000)
        result = engine.run()
        assert "metrics" in result
        assert result["metrics"]["total_trades"] >= 1

    def test_ma_cross_strategy(self):
        data = {"TCS": make_ohlcv(300, trend=0.0005)}
        strategy = MovingAverageCrossStrategy()
        engine = BacktestEngine(strategy=strategy, data=data, initial_capital=1_000_000)
        result = engine.run()
        metrics = result["metrics"]
        assert metrics["total_trades"] >= 0
        assert isinstance(metrics["sharpe_ratio"], float)
        assert metrics["max_drawdown_pct"] <= 0  # Drawdown is negative

    def test_equity_curve_is_generated(self):
        data = {"INFY": make_ohlcv(100)}
        engine = BacktestEngine(strategy=AlwaysBuyStrategy(), data=data, initial_capital=200_000)
        result = engine.run()
        assert len(result["equity_curve"]) > 0
        assert "equity" in result["equity_curve"][0]


class TestMetrics:
    def test_empty_equity_curve_returns_zeros(self):
        m = compute_metrics([], [], 100_000, datetime.utcnow(), datetime.utcnow())
        assert m["total_trades"] == 0
        assert m["cagr"] == 0.0

    def test_positive_returns_give_positive_cagr(self):
        base = datetime(2020, 1, 1)
        equity = [{"ts": (base + timedelta(days=i)).isoformat(), "equity": 100_000 + i * 50, "positions_value": 0}
                  for i in range(365)]
        trades = [{"net_pnl": 500, "entry_time": base, "exit_time": base + timedelta(days=10)}]
        m = compute_metrics(equity, trades, 100_000, base, base + timedelta(days=364))
        assert m["cagr"] > 0
        assert 0 <= m["win_rate"] <= 100


class TestRiskSizing:
    def test_fixed_fraction(self):
        from app.services.risk.sizing import fixed_fraction_size
        qty = fixed_fraction_size(capital=1_000_000, price=500, fraction_pct=5.0)
        assert qty > 0
        assert qty * 500 <= 1_000_000 * 0.05 * 1.01  # Within ~1% tolerance

    def test_risk_based_sizing(self):
        from app.services.risk.sizing import risk_based_size
        qty = risk_based_size(
            capital=1_000_000,
            entry_price=100,
            stop_loss_price=95,
            risk_per_trade_pct=1.0,
        )
        expected_risk = 1_000_000 * 0.01
        assert abs(qty * 5 - expected_risk) < qty * 5 * 0.05  # Within 5%

    def test_zero_stop_loss_returns_zero(self):
        from app.services.risk.sizing import risk_based_size
        assert risk_based_size(100_000, 100, 0) == 0
