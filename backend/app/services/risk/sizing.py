"""
Position sizing utilities.
All sizing methods return a quantity (number of shares/units).
"""

import math


def fixed_fraction_size(
    capital: float,
    price: float,
    fraction_pct: float = 5.0,
    lot_size: int = 1,
) -> int:
    """Allocate a fixed % of capital. Returns whole lot-size-aligned quantity."""
    if price <= 0:
        return 0
    target_value = capital * (fraction_pct / 100)
    raw_qty = target_value / price
    aligned = max(lot_size, int(raw_qty / lot_size) * lot_size)
    return aligned


def risk_based_size(
    capital: float,
    entry_price: float,
    stop_loss_price: float,
    risk_per_trade_pct: float = 1.0,
    lot_size: int = 1,
) -> int:
    """
    Risk a fixed % of capital per trade (stop-loss aware sizing).
    quantity = (capital × risk%) / (entry - stop_loss)
    """
    if stop_loss_price <= 0 or entry_price <= stop_loss_price:
        return 0
    risk_amount = capital * (risk_per_trade_pct / 100)
    risk_per_share = entry_price - stop_loss_price
    raw_qty = risk_amount / risk_per_share
    aligned = max(lot_size, int(raw_qty / lot_size) * lot_size)
    return aligned


def volatility_adjusted_size(
    capital: float,
    price: float,
    atr: float,
    target_portfolio_vol_pct: float = 1.0,
    lot_size: int = 1,
) -> int:
    """
    Volatility-adjusted sizing using ATR.
    Allocates less capital to high-volatility instruments.
    """
    if atr <= 0 or price <= 0:
        return 0
    risk_amount = capital * (target_portfolio_vol_pct / 100)
    raw_qty = risk_amount / atr
    aligned = max(lot_size, int(raw_qty / lot_size) * lot_size)
    return aligned


def kelly_size(
    capital: float,
    price: float,
    win_rate: float,
    avg_win: float,
    avg_loss: float,
    fraction: float = 0.25,  # Use quarter-Kelly for safety
    lot_size: int = 1,
) -> int:
    """
    Kelly criterion with a conservative fraction.
    fraction < 1.0 reduces drawdowns significantly.
    """
    if avg_loss == 0 or win_rate <= 0 or win_rate >= 1:
        return 0
    b = avg_win / abs(avg_loss)
    kelly_pct = (b * win_rate - (1 - win_rate)) / b
    if kelly_pct <= 0:
        return 0
    kelly_pct = min(kelly_pct * fraction, 0.25)  # Hard cap at 25%
    target_value = capital * kelly_pct
    raw_qty = target_value / price
    return max(lot_size, int(raw_qty / lot_size) * lot_size)
