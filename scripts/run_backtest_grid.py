"""Backtest every strategy across a diversified ticker universe and report
aggregate statistics -- with multiple-testing correction and a buy-and-hold
benchmark, so "significant" means something.

The question this answers: is an edge found on one ticker (e.g. logistic
regression on QQQ) real signal, or a ticker-specific fluke? Tickers are
grouped into categories -- index/ETF, mega-cap tech, non-tech large-cap --
so results can be sliced to see whether a strategy generalizes across
sectors or only "works" on trending mega-cap names.

Three bars, from weakest to strongest:
  1. raw p < 0.05 / bootstrap CI above zero -- per-test, ignores that 55
     tests were run, so ~2-3 hits are expected from noise alone
  2. survives Holm (FWER) or Benjamini-Hochberg (FDR) across all 55 tests
  3. beats buy-and-hold of the same ticker, not just zero

Run with: python scripts/run_backtest_grid.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from quant_backtester.data.loader import fetch_ohlcv
from quant_backtester.engine.validation import time_based_split
from quant_backtester.evaluation import GRID_TICKERS as TICKERS
from quant_backtester.evaluation import build_strategies, buy_and_hold_returns, evaluate
from quant_backtester.metrics.metrics import sharpe_ratio
from quant_backtester.metrics.multiple_testing import METHODS, adjust_pvalues, expected_max_sharpe

START, END = "2018-01-01", "2024-01-01"
OUT_PATH = Path(__file__).resolve().parent.parent / "results" / "backtest_grid_results.csv"


def run_one_ticker(ticker: str, spy_returns: pd.Series) -> list[dict]:
    data = fetch_ohlcv(ticker, START, END)
    train, test = time_based_split(data, test_size=0.2)
    benchmark = buy_and_hold_returns(test)
    spy_sharpe = sharpe_ratio(spy_returns.reindex(test.index).fillna(0.0))

    rows = []
    for name, strategy in build_strategies(train).items():
        rows.append({
            "ticker": ticker,
            "category": TICKERS[ticker],
            "strategy": name,
            "test_start": test.index.min().date(),
            "test_end": test.index.max().date(),
            **evaluate(test, strategy, benchmark),
            "spy_bh_sharpe": spy_sharpe,
        })
    return rows


def main() -> None:
    spy_full = fetch_ohlcv("SPY", START, END)
    _, spy_test = time_based_split(spy_full, test_size=0.2)
    spy_returns = buy_and_hold_returns(spy_test)

    all_rows: list[dict] = []
    for ticker, category in TICKERS.items():
        print(f"Running {ticker} ({category})...")
        try:
            all_rows.extend(run_one_ticker(ticker, spy_returns))
        except Exception as exc:
            print(f"  skipped {ticker}: {exc}")

    df = pd.DataFrame(all_rows)
    df["significant_positive"] = df["ci_lower"] > 0
    df["significant_positive_block"] = df["block_ci_lower"] > 0
    for method in METHODS:
        df[f"p_{method}"] = adjust_pvalues(df["p_value"], method)
    df["p_vs_buy_hold_bh"] = adjust_pvalues(df["p_vs_buy_hold"], "bh")

    pd.set_option("display.width", 200)
    pd.set_option("display.max_rows", None)

    cols = ["ticker", "category", "strategy", "sharpe", "bh_sharpe", "time_in_market",
            "p_value", "p_holm", "p_bh", "p_vs_buy_hold", "significant_positive"]
    print("\n=== Per ticker x strategy (sorted by raw p-value) ===")
    print(df.sort_values("p_value")[cols].to_string(index=False, float_format="%.4f"))

    n = len(df)
    print(f"\n=== How many of {n} tests pass each bar (alpha = 0.05) ===")
    print(f"  bootstrap CI above zero (iid)        : {df['significant_positive'].sum()}")
    print(f"  bootstrap CI above zero (20d blocks) : {df['significant_positive_block'].sum()}")
    print(f"  raw t-test p < 0.05                  : {(df['p_value'] < 0.05).sum()}")
    for method in METHODS:
        print(f"  {method:<36s} : {(df[f'p_{method}'] < 0.05).sum()}")
    print(f"  beats buy-and-hold, raw p < 0.05     : {(df['p_vs_buy_hold'] < 0.05).sum()}")
    print(f"  beats buy-and-hold, BH-adjusted      : {(df['p_vs_buy_hold_bh'] < 0.05).sum()}")
    emax = expected_max_sharpe(n, int(df["n_days"].median()))
    print(f"  best observed Sharpe {df['sharpe'].max():.2f} vs. expected best of {n} zero-edge trials: {emax:.2f}")

    print("\n=== Aggregate by strategy (across all tickers) ===")
    agg = df.groupby("strategy").agg(
        avg_sharpe=("sharpe", "mean"),
        avg_bh_sharpe=("bh_sharpe", "mean"),
        min_sharpe=("sharpe", "min"),
        max_sharpe=("sharpe", "max"),
        pct_significant_positive=("significant_positive", "mean"),
        n_beat_buy_hold=("excess_sharpe", lambda s: int((s > 0).sum())),
    ).sort_values("avg_sharpe", ascending=False)
    print(agg.to_string(float_format="%.2f"))

    print("\n=== Aggregate by strategy x category (avg Sharpe; buy-and-hold for reference) ===")
    agg2 = df.groupby(["strategy", "category"])["sharpe"].mean().unstack()
    agg2.loc["(buy_and_hold)"] = df.groupby("category")["bh_sharpe"].mean()
    print(agg2.to_string(float_format="%.2f"))

    corr = np.corrcoef(df["sharpe"], df["bh_sharpe"])[0, 1]
    print(f"\nCorrelation of strategy Sharpe with same-ticker buy-and-hold Sharpe: {corr:.2f}")

    OUT_PATH.parent.mkdir(exist_ok=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"\nSaved full results to {OUT_PATH}")


if __name__ == "__main__":
    main()
