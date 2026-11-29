"""Significance tests and multiple-testing corrections.

Testing 55 strategy/ticker combinations at 5% each means ~2-3 "significant"
results are expected from pure noise even if no strategy has any edge.
A per-test p-value only answers "is THIS result unlikely by chance?"; when
you pick the best results out of many, you need to answer "is the BEST of
N results unlikely by chance?" instead. That's what these corrections do.

Which correction to use:
  - Bonferroni (p * m): controls the chance of even ONE false positive
    (family-wise error rate). Simple, very conservative.
  - Holm: controls the same thing as Bonferroni but is uniformly more
    powerful -- there's no reason to prefer plain Bonferroni over it.
  - Benjamini-Hochberg (BH): controls the expected FRACTION of reported
    discoveries that are false (false discovery rate). The right default
    for screening a grid of candidates, where a few false leads are fine.
  - Benjamini-Yekutieli (BY): BH made valid under arbitrary dependence
    between tests. Relevant here: SPY/QQQ/MSFT/NVDA returns are highly
    correlated, and so are strategies run on the same ticker.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

METHODS = ("bonferroni", "holm", "bh", "by")


def mean_return_pvalue(returns: pd.Series | np.ndarray, alternative: str = "greater") -> float:
    """One-sample t-test p-value for H0: mean periodic return <= 0.

    This is the same test as "is the Sharpe ratio > 0": the t-statistic is
    sharpe_per_period * sqrt(n). Returns 1.0 for empty or constant series
    (no evidence of anything).
    """
    r = np.asarray(returns, dtype=float)
    if len(r) < 2 or np.std(r) < 1e-12:
        return 1.0
    return float(stats.ttest_1samp(r, 0.0, alternative=alternative).pvalue)


def excess_return_pvalue(
    returns: pd.Series | np.ndarray,
    benchmark_returns: pd.Series | np.ndarray,
    alternative: str = "greater",
) -> float:
    """Paired t-test p-value for H0: strategy does not beat the benchmark.

    "Beats zero" is a weak bar for a long-only strategy on an asset that
    went up -- buy-and-hold beats zero too. This tests the daily return
    DIFFERENCE against the benchmark instead.
    """
    r = np.asarray(returns, dtype=float)
    b = np.asarray(benchmark_returns, dtype=float)
    if len(r) != len(b):
        raise ValueError("returns and benchmark_returns must be the same length (aligned dates)")
    return mean_return_pvalue(r - b, alternative=alternative)


def adjust_pvalues(pvalues, method: str = "holm") -> np.ndarray:
    """Return multiple-testing-adjusted p-values, in the original order.

    Reject H0 for test i at level alpha iff adjusted[i] <= alpha. Methods:
    "bonferroni", "holm" (both FWER), "bh", "by" (both FDR).
    """
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}")

    p = np.asarray(pvalues, dtype=float)
    m = len(p)
    if m == 0:
        return p

    order = np.argsort(p)
    sorted_p = p[order]
    rank = np.arange(1, m + 1)

    if method == "bonferroni":
        adjusted_sorted = sorted_p * m
    elif method == "holm":
        # Step-down: the k-th smallest p is compared against alpha / (m - k + 1),
        # and an adjusted p can never be smaller than the one before it.
        adjusted_sorted = np.maximum.accumulate(sorted_p * (m - rank + 1))
    else:
        # Step-up: the k-th smallest p is compared against k/m * alpha (BH),
        # or k/(m * H_m) * alpha under arbitrary dependence (BY).
        dependence_penalty = 1.0 if method == "bh" else np.sum(1.0 / rank)
        raw = sorted_p * m * dependence_penalty / rank
        adjusted_sorted = np.minimum.accumulate(raw[::-1])[::-1]

    adjusted = np.empty(m)
    adjusted[order] = np.minimum(adjusted_sorted, 1.0)
    return adjusted


def expected_max_sharpe(n_trials: int, n_periods: int, periods_per_year: int = 252) -> float:
    """Expected highest annualized Sharpe among `n_trials` zero-edge strategies.

    From Bailey & Lopez de Prado's Deflated Sharpe Ratio: the expected max
    of N standard normals, scaled to an annualized Sharpe estimated over
    `n_periods`. Assumes independent trials (correlated trials make the
    true number somewhat lower). If your best backtest doesn't clear this,
    it's indistinguishable from the best of N coin flips.
    """
    if n_trials < 2:
        return 0.0
    euler_gamma = 0.5772156649
    z_max = (1 - euler_gamma) * stats.norm.ppf(1 - 1 / n_trials) + euler_gamma * stats.norm.ppf(
        1 - 1 / (n_trials * np.e)
    )
    return float(z_max * np.sqrt(periods_per_year / n_periods))
