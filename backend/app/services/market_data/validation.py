"""Data quality validation for OHLCV candles."""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ValidationResult:
    is_valid: bool
    issues: list[str] = field(default_factory=list)
    rows_removed: int = 0
    original_rows: int = 0

    def add_issue(self, msg: str) -> None:
        self.issues.append(msg)
        self.is_valid = False


def validate_ohlcv(df: pd.DataFrame, symbol: str = "") -> tuple[pd.DataFrame, ValidationResult]:
    """
    Validate and clean an OHLCV DataFrame.
    Returns (cleaned_df, validation_result).
    """
    result = ValidationResult(is_valid=True, original_rows=len(df))

    if df.empty:
        result.add_issue("Empty DataFrame")
        return df, result

    required = {"timestamp", "open", "high", "low", "close", "volume"}
    missing = required - set(df.columns)
    if missing:
        result.add_issue(f"Missing columns: {missing}")
        return df, result

    df = df.copy()

    # Remove duplicate timestamps
    dupes = df.duplicated("timestamp")
    if dupes.any():
        result.add_issue(f"Removed {dupes.sum()} duplicate timestamps")
        df = df[~dupes]

    # Sort ascending
    df = df.sort_values("timestamp").reset_index(drop=True)

    # Drop rows with NaN OHLCV
    before = len(df)
    df = df.dropna(subset=["open", "high", "low", "close"])
    if len(df) < before:
        result.add_issue(f"Dropped {before - len(df)} rows with NaN prices")

    # Basic OHLC consistency: high >= low, high >= open, high >= close
    bad_high = df["high"] < df["low"]
    bad_open = df["high"] < df["open"]
    bad_close = df["high"] < df["close"]
    bad = bad_high | bad_open | bad_close
    if bad.any():
        result.add_issue(f"Removed {bad.sum()} rows with invalid OHLC relationships")
        df = df[~bad]

    # Remove zero / negative prices
    zero_price = (df[["open", "high", "low", "close"]] <= 0).any(axis=1)
    if zero_price.any():
        result.add_issue(f"Removed {zero_price.sum()} rows with zero/negative prices")
        df = df[~zero_price]

    # Flag extreme price jumps (>50% single bar — likely data error)
    if len(df) > 1:
        returns = df["close"].pct_change().abs()
        extreme = returns > 0.50
        if extreme.any():
            result.add_issue(
                f"WARNING: {extreme.sum()} candle(s) with >50% price move (possible data error)"
            )
            # Don't remove — just warn, as circuit limit stocks can gap

    # Negative volume
    neg_vol = df["volume"] < 0
    if neg_vol.any():
        df.loc[neg_vol, "volume"] = 0
        result.add_issue(f"Fixed {neg_vol.sum()} negative volume values → 0")

    result.rows_removed = result.original_rows - len(df)
    if result.rows_removed > 0 or result.issues:
        logger.warning(
            "Data validation issues",
            symbol=symbol,
            issues=result.issues,
            rows_removed=result.rows_removed,
        )
    else:
        result.is_valid = True

    return df.reset_index(drop=True), result
