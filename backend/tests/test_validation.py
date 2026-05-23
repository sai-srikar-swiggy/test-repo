"""Unit tests for data validation."""

import pandas as pd
import numpy as np
import pytest
from datetime import datetime, timezone

from app.services.market_data.validation import validate_ohlcv


def make_df(rows):
    return pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close", "volume"])


class TestValidateOHLCV:
    def test_valid_data_passes(self):
        df = make_df([
            (datetime(2023, 1, i, tzinfo=timezone.utc), 100, 105, 98, 102, 1000)
            for i in range(1, 11)
        ])
        result, vr = validate_ohlcv(df, "TEST")
        assert vr.is_valid or len(vr.issues) == 0
        assert len(result) == 10

    def test_removes_duplicate_timestamps(self):
        rows = [(datetime(2023, 1, 1, tzinfo=timezone.utc), 100, 105, 98, 102, 1000)] * 3
        df = make_df(rows)
        result, vr = validate_ohlcv(df)
        assert len(result) == 1
        assert any("duplicate" in i.lower() for i in vr.issues)

    def test_removes_invalid_ohlc(self):
        df = make_df([
            (datetime(2023, 1, 1, tzinfo=timezone.utc), 100, 90, 85, 88, 1000),  # high < low
            (datetime(2023, 1, 2, tzinfo=timezone.utc), 100, 105, 98, 102, 1000),
        ])
        result, vr = validate_ohlcv(df)
        assert len(result) == 1

    def test_removes_zero_price(self):
        df = make_df([
            (datetime(2023, 1, 1, tzinfo=timezone.utc), 0, 0, 0, 0, 0),
            (datetime(2023, 1, 2, tzinfo=timezone.utc), 100, 105, 98, 102, 1000),
        ])
        result, vr = validate_ohlcv(df)
        assert len(result) == 1

    def test_fixes_negative_volume(self):
        df = make_df([
            (datetime(2023, 1, 1, tzinfo=timezone.utc), 100, 105, 98, 102, -500),
        ])
        result, vr = validate_ohlcv(df)
        assert result["volume"].iloc[0] == 0

    def test_empty_df_returns_invalid(self):
        _, vr = validate_ohlcv(pd.DataFrame())
        assert not vr.is_valid

    def test_missing_columns_returns_invalid(self):
        df = pd.DataFrame({"timestamp": [], "close": []})
        _, vr = validate_ohlcv(df)
        assert not vr.is_valid
        assert any("missing" in i.lower() for i in vr.issues)
