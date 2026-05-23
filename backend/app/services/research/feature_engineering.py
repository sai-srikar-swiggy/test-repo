"""
Feature engineering pipeline for strategy research and ML experiments.
All features are computed from a standard OHLCV DataFrame.
"""

import numpy as np
import pandas as pd

from app.services.research.factor_utils import (
    atr, bollinger_bands, historical_volatility,
    macd, moving_average, obv, rsi,
)


def build_feature_set(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add a standard set of technical features to an OHLCV DataFrame.
    Returns a new DataFrame with all original columns plus features.
    Features are prefixed by category (e.g., trend_, momentum_, vol_).
    """
    result = df.copy()
    close = df["close"]
    high = df["high"]
    low = df["low"]
    volume = df["volume"].astype(float)

    # ── Trend ──────────────────────────────────────────
    for period in [5, 10, 20, 50, 200]:
        result[f"trend_sma_{period}"] = moving_average(close, period, "SMA")
        result[f"trend_ema_{period}"] = moving_average(close, period, "EMA")

    result["trend_price_vs_sma20"] = close / result["trend_sma_20"] - 1
    result["trend_price_vs_sma50"] = close / result["trend_sma_50"] - 1
    result["trend_sma_cross_5_20"] = result["trend_sma_5"] - result["trend_sma_20"]
    result["trend_sma_cross_20_50"] = result["trend_sma_20"] - result["trend_sma_50"]

    macd_df = macd(close)
    result["trend_macd"] = macd_df["macd"]
    result["trend_macd_signal"] = macd_df["signal"]
    result["trend_macd_hist"] = macd_df["histogram"]

    # ── Momentum ───────────────────────────────────────
    for period in [5, 10, 20, 60, 252]:
        result[f"mom_return_{period}"] = close.pct_change(period)

    result["mom_rsi_14"] = rsi(close, 14)
    result["mom_rsi_21"] = rsi(close, 21)

    # Rate of change
    for period in [5, 10, 20]:
        result[f"mom_roc_{period}"] = (close - close.shift(period)) / close.shift(period)

    # ── Volatility ─────────────────────────────────────
    for period in [5, 10, 20]:
        result[f"vol_atr_{period}"] = atr(high, low, close, period)
        result[f"vol_atr_norm_{period}"] = result[f"vol_atr_{period}"] / close

    result["vol_hv_20"] = historical_volatility(close, 20)
    result["vol_hv_60"] = historical_volatility(close, 60)

    bb = bollinger_bands(close)
    result["vol_bb_width"] = bb["bandwidth"]
    result["vol_bb_pct_b"] = bb["pct_b"]

    # ── Volume ─────────────────────────────────────────
    result["vol_volume_ratio_20"] = volume / volume.rolling(20).mean()
    result["vol_obv"] = obv(close, volume)
    result["vol_obv_ratio"] = result["vol_obv"] / result["vol_obv"].rolling(20).mean()

    # ── Price-derived ──────────────────────────────────
    result["price_high_low_ratio"] = (high - low) / close
    result["price_body_ratio"] = (df["close"] - df["open"]).abs() / (high - low).replace(0, np.nan)
    result["price_gap"] = df["open"] / df["close"].shift(1) - 1

    # Drop NaNs introduced by rolling windows
    result = result.replace([np.inf, -np.inf], np.nan)
    return result


def normalize_features(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    """Z-score normalize feature columns in-place."""
    result = df.copy()
    for col in feature_cols:
        mean = result[col].mean()
        std = result[col].std()
        if std > 0:
            result[col] = (result[col] - mean) / std
    return result
