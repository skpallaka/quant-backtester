"""Out-of-sample follow-up to run_backtest_grid.py: does anything that
looked good in the grid hold up on data that played no part in picking it?

The grid's test window (~2022-10 to 2023-12) was used to SELECT the 4
"significant" candidates, so it's no longer out-of-sample for them. Three
checks, each answering a different question:

  A) Fresh holdout: train on 2018-2023, test on 2024-01-01 onward -- data
     that didn't exist in any form when the candidates were picked. The 4
     candidates are pre-registered below, so Holm is applied across 4
     tests (not 55); all 55 combinations are also reported with BH.
  B) Yearly walk-forward (expanding window, re-fit each year): one
     out-of-sample result per year 2020-present, so a result can be seen
     to hold (or not) across different market regimes.
  C) "Why only tech?": using the walk-forward panel (ticker x strategy x
     year), test whether the tech advantage is a property of the
     strategies or just of tech stocks having gone up -- i.e. does it
     survive controlling for the ticker's own buy-and-hold Sharpe?

Run with: python scripts/run_walk_forward.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from quant_backtester.data.loader import fetch_ohlcv
from quant_backtester.engine.backtest import BacktestEngine
from quant_backtester.engine.validation import walk_forward_splits
from quant_backtester.evaluation import COST_BPS, GRID_TICKERS, build_strategies, buy_and_hold_returns, evaluate
from quant_backtester.metrics.metrics import sharpe_ratio
from quant_backtester.metrics.multiple_testing import adjust_pvalues, excess_return_pvalue, mean_return_pvalue

START, END = "2018-01-01", "2026-11-28"
HOLDOUT_START = "2024-01-01"
FIRST_WALK_FORWARD_YEAR = 2020

# The 4 combinations whose bootstrap CI cleared zero in the original grid.
# Fixed here BEFORE looking at holdout data, so they're the only tests the
# Holm correction in section A has to account for.
CANDIDATES = [
    ("NVDA", "logistic_regression"),
    ("QQQ", "logistic_regression"),
    ("MSFT", "logistic_regression"),
    ("NVDA", "moving_average_crossover"),
]

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"


def run_holdout(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for ticker, df in data.items():
        train, test = df[df.index < HOLDOUT_START], df[df.index >= HOLDOUT_START]
        benchmark = buy_and_hold_returns(test)
        for name, strategy in build_strategies(train).items():
            rows.append({"ticker": ticker, "category": GRID_TICKERS[ticker], "strategy": name,
                         **evaluate(test, strategy, benchmark)})
    out = pd.DataFrame(rows)
    out["p_bh"] = adjust_pvalues(out["p_value"], "bh")
    out["p_vs_buy_hold_bh"] = adjust_pvalues(out["p_vs_buy_hold"], "bh")

    is_candidate = [(t, s) in CANDIDATES for t, s in zip(out["ticker"], out["strategy"])]
    out["candidate"] = is_candidate
    out["p_holm_candidates"] = np.nan
    out.loc[out["candidate"], "p_holm_candidates"] = adjust_pvalues(out.loc[out["candidate"], "p_value"], "holm")
    return out


def run_walk_forward(data: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (per-year panel, pooled-across-years summary)."""
    panel_rows, pooled_rows = [], []
    for ticker, df in data.items():
        strategy_returns: dict[str, list[pd.Series]] = {}
        benchmark_returns: list[pd.Series] = []
        for year, train, test in walk_forward_splits(df, FIRST_WALK_FORWARD_YEAR):
            benchmark = buy_and_hold_returns(test)
            benchmark_returns.append(benchmark)
            for name, strategy in build_strategies(train).items():
                result = BacktestEngine(test, strategy, cost_bps=COST_BPS).run()
                strategy_returns.setdefault(name, []).append(result.returns)
                panel_rows.append({
                    "ticker": ticker, "category": GRID_TICKERS[ticker], "strategy": name, "year": year,
                    "sharpe": sharpe_ratio(result.returns), "bh_sharpe": sharpe_ratio(benchmark),
                    "time_in_market": float((result.positions > 0).mean()),
                })

        pooled_benchmark = pd.concat(benchmark_returns)
        for name, parts in strategy_returns.items():
            pooled = pd.concat(parts)
            yearly = [sharpe_ratio(p) for p in parts]
            pooled_rows.append({
                "ticker": ticker, "category": GRID_TICKERS[ticker], "strategy": name,
                "sharpe": sharpe_ratio(pooled), "bh_sharpe": sharpe_ratio(pooled_benchmark),
                "p_value": mean_return_pvalue(pooled),
                "p_vs_buy_hold": excess_return_pvalue(pooled, pooled_benchmark),
                "years_positive": sum(s > 0 for s in yearly), "n_years": len(yearly),
            })

    pooled = pd.DataFrame(pooled_rows)
    pooled["p_bh"] = adjust_pvalues(pooled["p_value"], "bh")
    pooled["p_vs_buy_hold_bh"] = adjust_pvalues(pooled["p_vs_buy_hold"], "bh")
    is_candidate = [(t, s) in CANDIDATES for t, s in zip(pooled["ticker"], pooled["strategy"])]
    pooled["candidate"] = is_candidate
    pooled["p_holm_candidates"] = np.nan
    pooled.loc[pooled["candidate"], "p_holm_candidates"] = adjust_pvalues(
        pooled.loc[pooled["candidate"], "p_value"], "holm"
    )
    return pd.DataFrame(panel_rows), pooled


def ols(y: np.ndarray, X: np.ndarray, names: list[str], clusters: np.ndarray) -> pd.DataFrame:
    """OLS with standard errors clustered by `clusters` (here: ticker).

    The panel's rows aren't independent -- 5 strategies on the same ticker
    in the same year all ride the same price path -- so classical standard
    errors would overstate the t-stats. Clustering by ticker lets errors
    correlate freely within a ticker (across strategies AND years).
    """
    X = np.column_stack([np.ones(len(y)), X])
    n, k = X.shape
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    bread = np.linalg.inv(X.T @ X)
    groups = np.unique(clusters)
    meat = sum(np.outer(X[clusters == g].T @ resid[clusters == g], X[clusters == g].T @ resid[clusters == g])
               for g in groups)
    g = len(groups)
    cov = bread @ meat @ bread * (g / (g - 1)) * ((n - 1) / (n - k))
    se = np.sqrt(np.diag(cov))
    return pd.DataFrame({"coef": beta, "cluster_se": se, "t": beta / se}, index=["const", *names])


def why_tech(panel: pd.DataFrame) -> None:
    panel = panel.assign(is_tech=(panel["category"] == "mega_cap_tech").astype(float),
                         excess_sharpe=panel["sharpe"] - panel["bh_sharpe"])

    print("\n=== C) Why only tech? (walk-forward panel: ticker x strategy x year) ===")
    print("\nAvg Sharpe by category -- strategy vs. simply holding the same tickers:")
    by_cat = panel.groupby("category")[["sharpe", "bh_sharpe", "excess_sharpe"]].mean()
    print(by_cat.to_string(float_format="%.2f"))

    print("\nTech minus non-tech gap in avg Sharpe, by year (strategy gap vs. buy-and-hold gap):")
    gap = panel[panel["category"] != "index_etf"].groupby(["year", "category"])[["sharpe", "bh_sharpe"]].mean()
    gap = (gap.xs("mega_cap_tech", level="category") - gap.xs("non_tech_large_cap", level="category"))
    gap.columns = ["strategy_gap", "buy_hold_gap"]
    print(gap.to_string(float_format="%+.2f"))

    corr = np.corrcoef(panel["sharpe"], panel["bh_sharpe"])[0, 1]
    print(f"\nCorrelation of strategy Sharpe with same ticker-year buy-and-hold Sharpe: {corr:.2f}")

    print(f"\nOLS over {len(panel)} rows, standard errors clustered by ticker ({panel['ticker'].nunique()} clusters)")
    print("\nstrategy_sharpe ~ is_tech                 (the raw 'tech effect')")
    clusters = panel["ticker"].to_numpy()
    print(ols(panel["sharpe"].to_numpy(), panel[["is_tech"]].to_numpy(), ["is_tech"], clusters).to_string(float_format="%.3f"))
    print("\nstrategy_sharpe ~ is_tech + bh_sharpe     (tech effect after controlling for the stock's own trend)")
    print(ols(panel["sharpe"].to_numpy(), panel[["is_tech", "bh_sharpe"]].to_numpy(),
              ["is_tech", "bh_sharpe"], clusters).to_string(float_format="%.3f"))


def main() -> None:
    data = {}
    for ticker in GRID_TICKERS:
        print(f"Loading {ticker}...")
        data[ticker] = fetch_ohlcv(ticker, START, END)

    pd.set_option("display.width", 200)
    pd.set_option("display.max_rows", None)

    holdout = run_holdout(data)
    days = holdout["n_days"].iloc[0]
    print(f"\n=== A) Fresh holdout: train 2018-2023, test {HOLDOUT_START} onward ({days} trading days) ===")
    print("\nPre-registered candidates (Holm across these 4):")
    cols = ["ticker", "strategy", "sharpe", "bh_sharpe", "total_return", "bh_total_return",
            "p_value", "p_holm_candidates", "p_vs_buy_hold"]
    print(holdout[holdout["candidate"]][cols].to_string(index=False, float_format="%.4f"))
    print(f"\nAll {len(holdout)} combinations:")
    print(f"  raw p < 0.05: {(holdout['p_value'] < 0.05).sum()}   "
          f"BH-adjusted: {(holdout['p_bh'] < 0.05).sum()}   "
          f"beat buy-and-hold (BH-adjusted): {(holdout['p_vs_buy_hold_bh'] < 0.05).sum()}   "
          f"higher Sharpe than buy-and-hold: {(holdout['excess_sharpe'] > 0).sum()}")
    holdout.to_csv(RESULTS_DIR / "holdout_2024_results.csv", index=False)

    panel, pooled = run_walk_forward(data)
    years = sorted(panel["year"].unique())
    print(f"\n=== B) Yearly walk-forward, expanding window, {years[0]}-{years[-1]} ===")
    print("\nPer-year Sharpe for the 4 candidates:")
    cand_panel = panel[[(t, s) in CANDIDATES for t, s in zip(panel["ticker"], panel["strategy"])]]
    print(cand_panel.pivot_table(index=["ticker", "strategy"], columns="year", values="sharpe")
          .to_string(float_format="%+.2f"))
    print("\nBuy-and-hold Sharpe, same years:")
    print(panel[panel["ticker"].isin({t for t, _ in CANDIDATES})]
          .pivot_table(index="ticker", columns="year", values="bh_sharpe").to_string(float_format="%+.2f"))
    print("\nPooled across all years (Holm across the 4 candidates):")
    cols = ["ticker", "strategy", "sharpe", "bh_sharpe", "years_positive", "n_years",
            "p_value", "p_holm_candidates", "p_vs_buy_hold"]
    print(pooled[pooled["candidate"]][cols].to_string(index=False, float_format="%.4f"))
    print(f"\nAll {len(pooled)} combinations, pooled:")
    print(f"  raw p < 0.05: {(pooled['p_value'] < 0.05).sum()}   "
          f"BH-adjusted: {(pooled['p_bh'] < 0.05).sum()}   "
          f"beat buy-and-hold (BH-adjusted): {(pooled['p_vs_buy_hold_bh'] < 0.05).sum()}   "
          f"higher Sharpe than buy-and-hold: {(pooled['sharpe'] > pooled['bh_sharpe']).sum()}")
    panel.to_csv(RESULTS_DIR / "walk_forward_panel.csv", index=False)
    pooled.to_csv(RESULTS_DIR / "walk_forward_pooled.csv", index=False)

    why_tech(panel)
    print(f"\nSaved results to {RESULTS_DIR}/holdout_2024_results.csv, walk_forward_panel.csv, walk_forward_pooled.csv")


if __name__ == "__main__":
    main()
