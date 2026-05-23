"""
Factor calculation utilities for strategy research.
All functions operate on OHLCV DataFrames and return Series or DataFrames.
"""

import numpy as np
import pandas as pd


# ── Momentum factors ──────────────────────────────────────────────────────────

def price_momentum(close: pd.Series, lookback: int = 252, skip: int = 21) -> pd.Series:
    """12-1 month price momentum (skip last month to avoid reversal bias)."""
    return close.shift(skip) / close.shift(lookback) - 1


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line
    return pd.DataFrame({"macd": macd_line, "signal": signal_line, "histogram": histogram})


# ── Trend factors ─────────────────────────────────────────────────────────────

def moving_average(close: pd.Series, period: int, ma_type: str = "SMA") -> pd.Series:
    if ma_type.upper() == "EMA":
        return close.ewm(span=period, adjust=False).mean()
    if ma_type.upper() == "WMA":
        weights = np.arange(1, period + 1)
        return close.rolling(period).apply(lambda x: np.dot(x, weights) / weights.sum(), raw=True)
    return close.rolling(period).mean()


def adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.DataFrame:
    tr = pd.concat([
        high - low,
        (high - close.shift(1)).abs(),
        (low - close.shift(1)).abs(),
    ], axis=1).max(axis=1)

    dm_plus = (high - high.shift(1)).clip(lower=0)
    dm_minus = (low.shift(1) - low).clip(lower=0)
    # Zero out where the other is larger
    dm_plus = dm_plus.where(dm_plus > dm_minus, 0)
    dm_minus = dm_minus.where(dm_minus > dm_plus, 0)

    atr = tr.ewm(alpha=1 / period, adjust=False).mean()
    di_plus = 100 * dm_plus.ewm(alpha=1 / period, adjust=False).mean() / atr
    di_minus = 100 * dm_minus.ewm(alpha=1 / period, adjust=False).mean() / atr
    dx = 100 * (di_plus - di_minus).abs() / (di_plus + di_minus).replace(0, np.nan)
    adx_vals = dx.ewm(alpha=1 / period, adjust=False).mean()

    return pd.DataFrame({"adx": adx_vals, "di_plus": di_plus, "di_minus": di_minus})


def supertrend(
    high: pd.Series, low: pd.Series, close: pd.Series,
    period: int = 10, multiplier: float = 3.0,
) -> pd.DataFrame:
    hl2 = (high + low) / 2
    atr_vals = atr(high, low, close, period)
    upper_band = hl2 + multiplier * atr_vals
    lower_band = hl2 - multiplier * atr_vals

    st = pd.Series(index=close.index, dtype=float)
    direction = pd.Series(index=close.index, dtype=int)

    for i in range(1, len(close)):
        if close.iloc[i] > upper_band.iloc[i - 1]:
            direction.iloc[i] = 1
        elif close.iloc[i] < lower_band.iloc[i - 1]:
            direction.iloc[i] = -1
        else:
            direction.iloc[i] = direction.iloc[i - 1]

        st.iloc[i] = lower_band.iloc[i] if direction.iloc[i] == 1 else upper_band.iloc[i]

    return pd.DataFrame({"supertrend": st, "direction": direction})


# ── Volatility factors ────────────────────────────────────────────────────────

def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    tr = pd.concat([
        high - low,
        (high - close.shift(1)).abs(),
        (low - close.shift(1)).abs(),
    ], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False).mean()


def bollinger_bands(close: pd.Series, period: int = 20, std: float = 2.0) -> pd.DataFrame:
    ma = close.rolling(period).mean()
    std_dev = close.rolling(period).std()
    return pd.DataFrame({
        "upper": ma + std * std_dev,
        "middle": ma,
        "lower": ma - std * std_dev,
        "bandwidth": (std * std_dev * 2) / ma,
        "pct_b": (close - (ma - std * std_dev)) / (std * std_dev * 2),
    })


def historical_volatility(close: pd.Series, period: int = 20, annualize: bool = True) -> pd.Series:
    log_returns = np.log(close / close.shift(1))
    vol = log_returns.rolling(period).std()
    return vol * np.sqrt(252) if annualize else vol


# ── Volume factors ────────────────────────────────────────────────────────────

def vwap(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series) -> pd.Series:
    typical_price = (high + low + close) / 3
    return (typical_price * volume).cumsum() / volume.cumsum()


def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    direction = np.sign(close.diff()).fillna(0)
    return (direction * volume).cumsum()
