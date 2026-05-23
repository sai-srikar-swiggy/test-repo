"""
Performance metrics calculation for completed backtests.
All metrics are computed from the equity curve and trade log.
"""

import math
from datetime import datetime

import numpy as np
import pandas as pd


def compute_metrics(
    equity_curve: list[dict],
    trade_log: list[dict],
    initial_capital: float,
    start_date: datetime,
    end_date: datetime,
    risk_free_rate_annual: float = 0.065,  # ~6.5% (India 10yr G-sec)
) -> dict:
    """
    Compute all standard performance metrics.
    equity_curve: list of {ts, equity} dicts.
    trade_log: list of trade dicts with net_pnl, entry_time, exit_time etc.
    """
    if not equity_curve:
        return _empty_metrics()

    eq_df = pd.DataFrame(equity_curve)
    eq_df["ts"] = pd.to_datetime(eq_df["ts"])
    eq_df = eq_df.set_index("ts").sort_index()

    returns = eq_df["equity"].pct_change().dropna()
    final_equity = eq_df["equity"].iloc[-1]

    # Dates
    years = max((end_date - start_date).days / 365.25, 1 / 365)

    # Core return metrics
    total_return = (final_equity - initial_capital) / initial_capital
    cagr = (final_equity / initial_capital) ** (1 / years) - 1

    # Volatility (annualized daily returns std)
    daily_returns = eq_df["equity"].resample("D").last().pct_change().dropna()
    ann_vol = float(daily_returns.std() * math.sqrt(252)) if len(daily_returns) > 1 else 0.0

    # Sharpe ratio
    rfr_daily = (1 + risk_free_rate_annual) ** (1 / 252) - 1
    excess = daily_returns - rfr_daily
    sharpe = float(excess.mean() / excess.std() * math.sqrt(252)) if excess.std() > 0 else 0.0

    # Sortino ratio (downside deviation only)
    downside = daily_returns[daily_returns < rfr_daily]
    downside_std = float(downside.std() * math.sqrt(252)) if len(downside) > 1 else 0.0
    sortino = float(excess.mean() * math.sqrt(252) / downside_std) if downside_std > 0 else 0.0

    # Max drawdown
    rolling_max = eq_df["equity"].cummax()
    drawdown = (eq_df["equity"] - rolling_max) / rolling_max
    max_drawdown = float(drawdown.min())
    drawdown_curve = [
        {"ts": str(ts), "drawdown": round(float(v) * 100, 3)}
        for ts, v in drawdown.items()
    ]

    # Calmar ratio
    calmar = cagr / abs(max_drawdown) if max_drawdown != 0 else 0.0

    # Exposure (% of time in market)
    if trade_log:
        total_bars = len(eq_df)
        bars_in_market = sum(
            1 for row in equity_curve
            if row.get("positions_value", 0) > 0
        )
        exposure = bars_in_market / total_bars if total_bars > 0 else 0.0
    else:
        exposure = 0.0

    # Trade statistics
    if trade_log:
        trades_df = pd.DataFrame(trade_log)
        total_trades = len(trades_df)
        winning = trades_df[trades_df["net_pnl"] > 0]
        losing = trades_df[trades_df["net_pnl"] <= 0]

        win_rate = len(winning) / total_trades if total_trades > 0 else 0.0
        avg_win = float(winning["net_pnl"].mean()) if len(winning) > 0 else 0.0
        avg_loss = float(losing["net_pnl"].mean()) if len(losing) > 0 else 0.0

        gross_profit = float(winning["net_pnl"].sum()) if len(winning) > 0 else 0.0
        gross_loss = abs(float(losing["net_pnl"].sum())) if len(losing) > 0 else 0.0
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

        # Average holding period
        if "entry_time" in trades_df.columns and "exit_time" in trades_df.columns:
            trades_df["holding"] = (
                pd.to_datetime(trades_df["exit_time"]) - pd.to_datetime(trades_df["entry_time"])
            ).dt.days
            avg_holding_days = float(trades_df["holding"].mean())
        else:
            avg_holding_days = 0.0
    else:
        total_trades = 0
        win_rate = 0.0
        avg_win = 0.0
        avg_loss = 0.0
        profit_factor = 0.0
        avg_holding_days = 0.0

    return {
        "final_capital": round(final_equity, 2),
        "total_return_pct": round(total_return * 100, 3),
        "cagr": round(cagr * 100, 3),
        "sharpe_ratio": round(sharpe, 3),
        "sortino_ratio": round(sortino, 3),
        "calmar_ratio": round(calmar, 3),
        "max_drawdown_pct": round(max_drawdown * 100, 3),
        "annualized_volatility": round(ann_vol * 100, 3),
        "exposure_pct": round(exposure * 100, 2),
        "total_trades": total_trades,
        "winning_trades": len(winning) if trade_log else 0,
        "losing_trades": len(losing) if trade_log else 0,
        "win_rate": round(win_rate * 100, 2),
        "profit_factor": round(profit_factor, 3),
        "avg_win": round(avg_win, 2),
        "avg_loss": round(avg_loss, 2),
        "avg_holding_days": round(avg_holding_days, 1),
        "drawdown_curve": drawdown_curve,
    }


def _empty_metrics() -> dict:
    keys = [
        "final_capital", "total_return_pct", "cagr", "sharpe_ratio",
        "sortino_ratio", "calmar_ratio", "max_drawdown_pct", "annualized_volatility",
        "exposure_pct", "total_trades", "winning_trades", "losing_trades",
        "win_rate", "profit_factor", "avg_win", "avg_loss", "avg_holding_days",
    ]
    return {k: 0.0 for k in keys} | {"drawdown_curve": []}
