"""Shared evaluation for research scripts: run one strategy on one test
slice and score it against zero AND against buy-and-hold.

"Mean return > 0" is a weak null for a long-only strategy: on an asset
that went up, simply holding it beats zero. So every result here is also
reported relative to buy-and-hold of the same ticker over the same dates,
run through the same engine (same next-open fills, same transaction
costs) so the comparison is apples to apples.
"""

from __future__ import annotations

import pandas as pd

from quant_backtester.engine.backtest import BacktestEngine
from quant_backtester.engine.strategy import BuyAndHoldStrategy, Strategy
from quant_backtester.metrics.metrics import bootstrap_confidence_interval, max_drawdown, sharpe_ratio
from quant_backtester.metrics.multiple_testing import excess_return_pvalue, mean_return_pvalue
from quant_backtester.strategies.logistic import LogisticRegressionStrategy
from quant_backtester.strategies.mean_reversion import MeanReversionStrategy
from quant_backtester.strategies.momentum import MomentumStrategy
from quant_backtester.strategies.moving_average import MovingAverageCrossover
from quant_backtester.strategies.rsi import RSIStrategy

# The 11-ticker, 3-category universe used by run_backtest_grid.py and
# run_walk_forward.py (the broader 34-ticker universe for the Spark job
# lives in tickers.py).
GRID_TICKERS = {
    "SPY": "index_etf",
    "QQQ": "index_etf",
    "IWM": "index_etf",
    "TLT": "index_etf",
    "AAPL": "mega_cap_tech",
    "MSFT": "mega_cap_tech",
    "NVDA": "mega_cap_tech",
    "GOOGL": "mega_cap_tech",
    "JPM": "non_tech_large_cap",
    "XOM": "non_tech_large_cap",
    "JNJ": "non_tech_large_cap",
}

COST_BPS = 5.0
BLOCK_SIZE = 20


def build_strategies(train: pd.DataFrame) -> dict[str, Strategy]:
    """The five strategies with the parameters used throughout the research.
    Only the logistic model has anything to fit, and it sees `train` only.
    """
    logistic = LogisticRegressionStrategy()
    logistic.fit(train)
    return {
        "moving_average_crossover": MovingAverageCrossover(short_window=10, long_window=50),
        "rsi": RSIStrategy(period=14),
        "momentum": MomentumStrategy(lookback=20),
        "mean_reversion": MeanReversionStrategy(window=20, z_threshold=1.0),
        "logistic_regression": logistic,
    }


def buy_and_hold_returns(test: pd.DataFrame) -> pd.Series:
    return BacktestEngine(test, BuyAndHoldStrategy(), cost_bps=COST_BPS).run().returns


def evaluate(
    test: pd.DataFrame,
    strategy: Strategy,
    benchmark_returns: pd.Series,
    ci_random_state: int = 7,
) -> dict:
    """Backtest `strategy` on `test` and return a flat dict of metrics.

    `benchmark_returns` must be buy-and-hold of the same ticker over the
    same dates (see `buy_and_hold_returns`).
    """
    result = BacktestEngine(test, strategy, cost_bps=COST_BPS).run()
    r = result.returns
    iid_ci = bootstrap_confidence_interval(r.to_numpy(), n_resamples=1000, random_state=ci_random_state)
    block_ci = bootstrap_confidence_interval(
        r.to_numpy(), n_resamples=1000, random_state=ci_random_state, block_size=BLOCK_SIZE
    )
    benchmark_equity = (1 + benchmark_returns).cumprod()

    return {
        "n_days": len(r),
        "total_return": result.equity_curve.iloc[-1] / result.equity_curve.iloc[0] - 1,
        "sharpe": sharpe_ratio(r),
        "max_dd": max_drawdown(result.equity_curve),
        "time_in_market": float((result.positions > 0).mean()),
        "ci_lower": iid_ci["lower"],
        "ci_upper": iid_ci["upper"],
        "block_ci_lower": block_ci["lower"],
        "block_ci_upper": block_ci["upper"],
        "p_value": mean_return_pvalue(r),
        "bh_total_return": benchmark_equity.iloc[-1] - 1,
        "bh_sharpe": sharpe_ratio(benchmark_returns),
        "bh_max_dd": max_drawdown(benchmark_equity),
        "excess_sharpe": sharpe_ratio(r) - sharpe_ratio(benchmark_returns),
        "p_vs_buy_hold": excess_return_pvalue(r, benchmark_returns.reindex(r.index).fillna(0.0)),
    }
