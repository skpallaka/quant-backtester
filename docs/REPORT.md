# Do simple trading strategies have an edge? A multiple-testing-aware backtest study

**Summary.** I backtested 5 rule-based and ML trading strategies on 11
tickers (55 combinations). On the first out-of-sample window, 4
combinations looked significant on their own. After correcting for having
run 55 tests, **0 of 55 survive**. On fresh 2024–2026 data the 4 candidates
fail again (Holm-adjusted p ≥ 0.34). **No strategy beats simply buying and
holding the same ticker** in any test window. The apparent "only tech
works" pattern is **mostly explained by tech stocks going up**: once the
ticker's own buy-and-hold Sharpe is controlled for, the leftover tech
effect is small and not significant (+0.17 Sharpe, t = 1.83, clustered by
ticker).

All numbers come from `scripts/run_backtest_grid.py` and
`scripts/run_walk_forward.py`. Raw output is in `results/`.

---

## 1. Setup

| | |
|---|---|
| Universe | 11 tickers in 3 groups. **Index/ETF:** SPY, QQQ, IWM, TLT. **Mega-cap tech:** AAPL, MSFT, NVDA, GOOGL. **Non-tech large-cap:** JPM, XOM, JNJ |
| Strategies | MA crossover (10/50), RSI(14), momentum (20d), mean reversion (20d, z = 1.0), logistic regression on 5 price features. All are long-or-flat (no shorting) |
| Execution | A signal uses data up to the close of day *t* and is filled at the open of day *t+1*. 5 bps cost on traded notional |
| Data | Daily OHLCV from yfinance (split- and dividend-adjusted), 2018-01-02 to 2026-11-27 |

Parameters were fixed before testing and never tuned. Only the logistic
model is fitted, and it sees training data only.

## 2. Out-of-sample design

I used three tests, each on cleaner data than the last:

1. **Original split.** Train on the first 80% of 2018–2023 and test on the
   last 20% (2022-10-18 to 2023-12-29, 302 days). This is the window where
   the 4 "significant" results first showed up, so it was used to *pick*
   them and no longer counts as out-of-sample for them.
2. **Fresh holdout.** Train on 2018–2023 and test on 2024-01-02 to
   2026-11-27 (730 days). This data played no part in choosing the
   candidates. The 4 candidates were written into
   `run_walk_forward.py` before this data was looked at.
3. **Yearly walk-forward.** For each year from 2020 to 2026, refit on all
   earlier data and test on that year alone. That gives one out-of-sample
   result per market regime: the 2020 crash, the 2021 rally, the 2022 bear
   market and so on. Note that 2022–2023 overlaps window 1.

## 3. Statistical tests

- **Per-test significance.** I use a one-sided t-test of mean daily return
  > 0, which is the same as testing Sharpe > 0. I also report the
  original 95% bootstrap CI (1,000 resamples) and a 20-day **block
  bootstrap**. A block bootstrap resamples runs of consecutive days, which
  keeps the day-to-day dependence that shuffling single days destroys.
- **Multiple-testing correction.** Testing 55 combinations at α = 0.05
  means about 2–3 false positives are expected from noise alone. I
  correct the p-values for this:
  - **Holm** controls the chance of even one false positive. It is always
    at least as powerful as Bonferroni, so I use it instead. I apply it to
    the small set of pre-registered candidates, where one false claim is
    the thing to avoid.
  - **Benjamini–Hochberg (BH)** controls the expected share of false
    "discoveries" among the hits. I apply it to all 55, which is the
    usual setting for screening a grid. Benjamini–Yekutieli, which stays
    valid when tests are correlated, is reported too.
  - **Expected maximum Sharpe** (from Bailey & López de Prado's Deflated
    Sharpe Ratio): the best Sharpe you'd expect from 55 strategies that
    have no edge at all.
- **Benchmark.** Every strategy is also tested against **buy-and-hold of
  the same ticker** over the same dates, with the same costs and the same
  next-open fills. I use a paired t-test on the daily return difference.
  "Beats zero" is a weak bar for a long-only strategy on an asset that
  went up.

## 4. Results

### 4.1 Original window: 0 of 55 survive correction

| Bar (α = 0.05) | Passing |
|---|---|
| Bootstrap 95% CI above zero (original method) | 4 |
| Block-bootstrap CI above zero | 6 |
| Raw t-test p < 0.05 | 7 |
| Bonferroni / Holm / BH / BY across 55 | **0 / 0 / 0 / 0** |
| Beats same-ticker buy-and-hold (raw p) | **0** |

| Candidate | Sharpe | Buy & hold Sharpe | raw p | Holm (55) | BH (55) |
|---|---|---|---|---|---|
| NVDA logistic | 2.37 | 2.60 | 0.005 | 0.27 | 0.27 |
| QQQ logistic | 1.87 | 1.82 | 0.021 | 1.00 | 0.31 |
| MSFT logistic | 1.70 | 1.55 | 0.032 | 1.00 | 0.31 |
| NVDA MA crossover | 1.66 | 2.60 | 0.035 | 1.00 | 0.31 |

The best Sharpe, 2.37, is close to the 2.11 you'd expect as the top score
among 55 strategies with no edge. On the three candidate tickers, the logistic model was in the market
**88–93% of the time**, which makes it close to buy-and-hold with costs
added.

### 4.2 Fresh holdout (2024-01 to 2026-11): 0 of 4 candidates survive

| Candidate | Sharpe | Buy & hold Sharpe | Return | Buy & hold return | p | Holm (4) |
|---|---|---|---|---|---|---|
| NVDA logistic | 0.78 | 1.02 | +119% | +218% | 0.093 | 0.34 |
| QQQ logistic | 0.81 | 0.90 | +56% | +65% | 0.085 | 0.34 |
| MSFT logistic | 0.27 | 0.53 | +11% | +37% | 0.33 | 0.65 |
| NVDA MA | 0.16 | 1.02 | +1% | +218% | 0.39 | 0.65 |

All four earned less than holding the stock. Across all 55 combinations,
9 have raw p < 0.05, **0** survive BH, and **0** significantly beat
buy-and-hold. None of those 9 are the original candidates. All 9 are on
tickers whose buy-and-hold return was +60% or more, and 3 are on JNJ, a
non-tech stock that rallied in this period. The "winners" moved to
whichever stocks went up.

### 4.3 Walk-forward 2020–2026: beats zero sometimes, never beats buy-and-hold

| Candidate | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Pooled | p | Holm (4) | p vs buy & hold |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NVDA logistic | 1.57 | 1.34 | −0.57 | 2.07 | 1.59 | 1.19 | 0.09 | 0.96 | 0.006 | **0.023** | 0.95 |
| NVDA MA | 2.02 | 1.87 | −0.83 | 0.95 | 0.06 | 1.66 | 0.26 | 0.85 | 0.013 | **0.038** | 0.98 |
| QQQ logistic | 1.13 | 1.26 | −0.79 | 1.96 | 1.20 | 0.85 | 0.40 | 0.70 | 0.034 | 0.067 | 0.91 |
| MSFT logistic | 0.76 | 1.83 | −0.56 | 1.79 | 0.36 | 0.86 | 0.48 | 0.66 | 0.043 | 0.067 | 0.90 |
| *NVDA buy & hold* | 1.67 | 2.02 | −0.84 | 2.79 | 2.25 | 0.83 | −0.24 | 1.13 | | | |

Two NVDA strategies beat **zero** after Holm. They don't beat NVDA itself
(pooled Sharpe 0.96 and 0.85 vs. 1.13), and every candidate lost money in
2022, the one year tech fell. That is what you expect from a long-only
strategy on a rising stock, not from a real timing edge. Across all 55
pooled combinations, 18 beat zero at raw p < 0.05, **0** survive BH, and
**0** significantly beat buy-and-hold.

## 5. Why did only tech "work"?

The question is whether the strategies are good at tech, or whether tech
stocks simply went up from 2020 to 2026 and any long-biased strategy
benefited. I ran four checks on the walk-forward panel (385 rows: 11
tickers × 5 strategies × 7 years).

**1. The strategies follow the stock.** A strategy's Sharpe in a given
ticker-year correlates **0.62** with that ticker's buy-and-hold Sharpe in
the same year.

**2. Every category lags buy-and-hold, including tech.**

| Category | Strategy Sharpe | Buy & hold Sharpe | Difference |
|---|---|---|---|
| Mega-cap tech | 0.75 | 1.04 | −0.29 |
| Index/ETF | 0.43 | 0.59 | −0.16 |
| Non-tech large-cap | 0.30 | 0.74 | −0.45 |

**3. The tech advantage flips with the market.** When tech stocks fell
relative to non-tech (2022, 2026), the strategies' tech advantage turned
negative too:

| Year | Tech − non-tech, strategy Sharpe | Tech − non-tech, buy & hold Sharpe |
|---|---|---|
| 2020 | +1.12 | +1.23 |
| 2021 | +0.75 | +0.72 |
| 2022 | −0.44 | −1.48 |
| 2023 | +0.99 | +1.90 |
| 2024 | +0.53 | +0.88 |
| 2025 | +0.40 | −0.45 |
| 2026 | −0.20 | −0.74 |

**4. Controlling for the stock's own trend.** I regressed strategy Sharpe
on a tech dummy, with standard errors clustered by ticker:

| Model | Tech coefficient | t | Buy & hold Sharpe coefficient |
|---|---|---|---|
| Sharpe ~ tech | +0.375 | 2.42 | — |
| Sharpe ~ tech + buy & hold Sharpe | +0.171 | 1.83 | 0.534 (t = 17.4) |

About **half of the raw tech effect (0.375 → 0.171) goes away** once the stock's own
buy-and-hold Sharpe is accounted for. The remainder is not significant:
with 11 clusters, t = 1.83 gives p ≈ 0.10. The 0.53 slope says the
strategies capture about half of whatever the underlying stock does, which
fits strategies that are long about half the time.

**Conclusion.** The "only tech works" result comes from the period tested,
not from the strategies. Mega-cap tech had the strongest uptrend of
2018–2026, and long-biased strategies collect part of any uptrend. The
strategies show no stock-picking or timing skill beyond that, measured
either against buy-and-hold or after controlling for it.

## 6. Limitations

- **Small universe.** 11 tickers, with only 4 in tech and 3 in non-tech.
  The regression has 11 clusters, so its standard errors are themselves
  rough. A real test of the tech question needs dozens of tickers per
  sector (the 34-ticker universe in `tickers.py` is a starting point).
- **The walk-forward overlaps the selection window.** 2022 and 2023 overlap
  the window used to pick the candidates. The 2024–2026 holdout is the
  only fully clean test, and its 2026 portion is a partial year.
- **Long-only strategies only.** With `allow_short=True`, results would
  depend much less on market direction. That's a separate experiment.
- **Survivorship bias.** All 11 tickers still exist and are large today.
  That flatters every long-biased result, including buy-and-hold.
- **Fixed parameters.** Strategy parameters were never tuned. That avoids
  overfitting, but it also means this tests these exact settings, not the
  strategy ideas in general.

## 7. Reproduce

```bash
docker compose up -d postgres && python scripts/migrate.py
python scripts/run_backtest_grid.py    # section 4.1 -> results/backtest_grid_results.csv
python scripts/run_walk_forward.py     # sections 4.2, 4.3, 5 -> results/holdout_2024_results.csv,
                                       #   walk_forward_panel.csv, walk_forward_pooled.csv
```
