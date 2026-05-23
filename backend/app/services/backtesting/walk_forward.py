"""
Walk-forward testing and parameter sweep utilities.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Callable, Type

import pandas as pd

from app.core.logging import get_logger
from app.services.backtesting.engine import BacktestEngine, BaseStrategy
from app.services.backtesting.metrics import compute_metrics

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)


@dataclass
class WalkForwardConfig:
    train_months: int = 12
    test_months: int = 3
    step_months: int = 3   # How far to advance the window each fold
    min_train_months: int = 6


@dataclass
class ParameterSweepResult:
    parameters: dict
    metrics: dict
    fold: int = 0


def run_parameter_sweep(
    strategy_class: Type[BaseStrategy],
    data: dict[str, pd.DataFrame],
    param_grid: dict[str, list],
    initial_capital: float = 1_000_000.0,
    commission_pct: float = 0.0003,
    slippage_pct: float = 0.0005,
) -> list[ParameterSweepResult]:
    """
    Run the strategy with every combination of params in param_grid.
    Returns sorted results (best Sharpe first).
    """
    param_names = list(param_grid.keys())
    param_values = list(param_grid.values())
    combinations = list(itertools.product(*param_values))

    logger.info("Parameter sweep", combos=len(combinations), strategy=strategy_class.__name__)

    results: list[ParameterSweepResult] = []

    for combo in combinations:
        params = dict(zip(param_names, combo))
        try:
            strategy = strategy_class(parameters=params)
            engine = BacktestEngine(
                strategy=strategy,
                data=data,
                initial_capital=initial_capital,
                commission_pct=commission_pct,
                slippage_pct=slippage_pct,
            )
            result = engine.run()
            results.append(ParameterSweepResult(
                parameters=params,
                metrics=result["metrics"],
            ))
        except Exception as e:
            logger.warning("Sweep combo failed", params=params, error=str(e))

    results.sort(key=lambda r: r.metrics.get("sharpe_ratio", float("-inf")), reverse=True)
    logger.info("Sweep complete", best_sharpe=results[0].metrics.get("sharpe_ratio") if results else None)
    return results


def run_walk_forward(
    strategy_class: Type[BaseStrategy],
    data: dict[str, pd.DataFrame],
    best_params_for_fold: Callable[[pd.DataFrame], dict],
    config: WalkForwardConfig | None = None,
    initial_capital: float = 1_000_000.0,
) -> dict:
    """
    Walk-forward analysis.
    best_params_for_fold is a callable that takes a training DataFrame
    and returns the optimized parameters dict.
    """
    config = config or WalkForwardConfig()

    # Use first symbol's date range as the reference timeline
    ref_symbol = next(iter(data))
    ref_df = data[ref_symbol].copy()
    ref_df["timestamp"] = pd.to_datetime(ref_df["timestamp"])
    ref_df = ref_df.sort_values("timestamp")

    start = ref_df["timestamp"].iloc[0]
    end = ref_df["timestamp"].iloc[-1]

    folds = []
    cursor = start + pd.DateOffset(months=config.train_months)

    fold_index = 0
    while cursor + pd.DateOffset(months=config.test_months) <= end:
        train_start = cursor - pd.DateOffset(months=config.train_months)
        train_end = cursor
        test_start = cursor
        test_end = cursor + pd.DateOffset(months=config.test_months)

        # Slice training data
        train_data = {
            sym: df[(df["timestamp"] >= train_start) & (df["timestamp"] < train_end)]
            for sym, df in data.items()
        }
        test_data = {
            sym: df[(df["timestamp"] >= test_start) & (df["timestamp"] < test_end)]
            for sym, df in data.items()
        }

        logger.info("WF fold", fold=fold_index, train=f"{train_start:%Y-%m-%d}–{train_end:%Y-%m-%d}",
                    test=f"{test_start:%Y-%m-%d}–{test_end:%Y-%m-%d}")

        # Optimize on training window
        try:
            params = best_params_for_fold(train_data[ref_symbol])
        except Exception as e:
            logger.warning("Optimization failed for fold", fold=fold_index, error=str(e))
            params = {}

        # Test on out-of-sample window
        strategy = strategy_class(parameters=params)
        engine = BacktestEngine(strategy=strategy, data=test_data, initial_capital=initial_capital)
        result = engine.run()

        folds.append({
            "fold": fold_index,
            "train_start": str(train_start.date()),
            "train_end": str(train_end.date()),
            "test_start": str(test_start.date()),
            "test_end": str(test_end.date()),
            "parameters": params,
            "metrics": result["metrics"],
        })

        cursor += pd.DateOffset(months=config.step_months)
        fold_index += 1

    return {
        "folds": folds,
        "total_folds": len(folds),
        "avg_sharpe": sum(f["metrics"]["sharpe_ratio"] for f in folds) / len(folds) if folds else 0,
        "avg_cagr": sum(f["metrics"]["cagr"] for f in folds) / len(folds) if folds else 0,
    }
