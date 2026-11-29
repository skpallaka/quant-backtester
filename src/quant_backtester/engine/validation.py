"""Time-based train/test splitting.

A random split leaks the future into the past: if day 500 lands in train
and day 300 lands in test, a model fit on train has effectively seen
information from after the test period (autocorrelated features, a
regime shift, anything correlated with time). Financial time series data
must be split at a cutoff DATE, never shuffled, so training data is always
strictly earlier than everything it will be evaluated against.
"""

from __future__ import annotations

import pandas as pd


def time_based_split(data: pd.DataFrame, test_size: float = 0.2) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split `data` (sorted ascending by date) into (train, test) by position.

    The last `test_size` fraction of rows becomes the test set; everything
    before it is train. No shuffling -- train is always chronologically
    earlier than test.
    """
    if not data.index.is_monotonic_increasing:
        raise ValueError("data must be sorted ascending by date before splitting")
    if not 0.0 < test_size < 1.0:
        raise ValueError("test_size must be in (0, 1)")

    split_idx = int(len(data) * (1 - test_size))
    train = data.iloc[:split_idx]
    test = data.iloc[split_idx:]
    return train, test


def walk_forward_splits(
    data: pd.DataFrame,
    first_test_year: int,
    last_test_year: int | None = None,
    train_years: int | None = None,
) -> list[tuple[int, pd.DataFrame, pd.DataFrame]]:
    """Yearly walk-forward splits: [(test_year, train, test), ...].

    A single train/test split gives ONE out-of-sample number from ONE
    market regime. Walk-forward repeats the split once per calendar year:
    for each test year Y, train on everything before Jan 1 of Y and test
    on Y alone, so a model is re-fit as new data arrives -- the way it
    would actually be run -- and you get one out-of-sample result per
    regime (2020 crash, 2021 rally, 2022 bear market, ...) instead of one
    number that may just reflect which way the market went that year.

    `train_years=None` uses an expanding window (all prior history);
    an int uses a rolling window of that many years. Years with no test
    rows or no train rows are skipped.
    """
    if not data.index.is_monotonic_increasing:
        raise ValueError("data must be sorted ascending by date before splitting")
    if train_years is not None and train_years < 1:
        raise ValueError("train_years must be >= 1")

    last_test_year = last_test_year if last_test_year is not None else int(data.index.max().year)
    splits = []
    for year in range(first_test_year, last_test_year + 1):
        test_start = pd.Timestamp(year=year, month=1, day=1)
        test_end = pd.Timestamp(year=year + 1, month=1, day=1)
        train_start = (
            pd.Timestamp(year=year - train_years, month=1, day=1) if train_years is not None else data.index.min()
        )

        train = data[(data.index >= train_start) & (data.index < test_start)]
        test = data[(data.index >= test_start) & (data.index < test_end)]
        if len(train) and len(test):
            splits.append((year, train, test))
    return splits
