"""Statistical analysis helpers for strategy research."""

import numpy as np
import pandas as pd
from scipy import stats


def rolling_sharpe(returns: pd.Series, window: int = 252, risk_free: float = 0.065) -> pd.Series:
    """Rolling annualized Sharpe ratio."""
    rfr_daily = (1 + risk_free) ** (1 / 252) - 1
    excess = returns - rfr_daily
    return (excess.rolling(window).mean() / excess.rolling(window).std()) * np.sqrt(252)


def rolling_drawdown(equity: pd.Series) -> pd.Series:
    rolling_max = equity.cummax()
    return (equity - rolling_max) / rolling_max


def max_drawdown_duration(equity: pd.Series) -> int:
    """Return the longest drawdown duration in bars."""
    dd = rolling_drawdown(equity)
    in_dd = dd < 0
    if not in_dd.any():
        return 0
    durations = []
    current = 0
    for v in in_dd:
        if v:
            current += 1
        else:
            durations.append(current)
            current = 0
    return max(durations) if durations else current


def information_ratio(
    strategy_returns: pd.Series,
    benchmark_returns: pd.Series,
) -> float:
    """Annualized information ratio relative to a benchmark."""
    active = strategy_returns - benchmark_returns
    if active.std() == 0:
        return 0.0
    return float(active.mean() / active.std() * np.sqrt(252))


def t_test_mean(returns: pd.Series) -> tuple[float, float]:
    """One-sample t-test: H0 = mean return is 0. Returns (t_stat, p_value)."""
    t_stat, p_value = stats.ttest_1samp(returns.dropna(), 0)
    return float(t_stat), float(p_value)


def autocorrelation(returns: pd.Series, lags: int = 10) -> pd.Series:
    return pd.Series(
        [returns.autocorr(lag) for lag in range(1, lags + 1)],
        index=range(1, lags + 1),
    )


def tail_ratio(returns: pd.Series, pct: float = 0.05) -> float:
    """Ratio of absolute 95th percentile to absolute 5th percentile."""
    upper = abs(returns.quantile(1 - pct))
    lower = abs(returns.quantile(pct))
    return float(upper / lower) if lower != 0 else float("inf")


def annualized_return(equity_curve: pd.Series, periods_per_year: int = 252) -> float:
    if len(equity_curve) < 2:
        return 0.0
    total_return = equity_curve.iloc[-1] / equity_curve.iloc[0]
    years = len(equity_curve) / periods_per_year
    return float(total_return ** (1 / years) - 1)


def correlation_matrix(returns_df: pd.DataFrame) -> pd.DataFrame:
    """Compute pairwise Pearson correlations."""
    return returns_df.corr()


def factor_ic(factor_values: pd.Series, forward_returns: pd.Series) -> float:
    """Information Coefficient: Spearman rank correlation between factor and fwd returns."""
    common = factor_values.dropna().index.intersection(forward_returns.dropna().index)
    if len(common) < 10:
        return 0.0
    corr, _ = stats.spearmanr(factor_values[common], forward_returns[common])
    return float(corr)
