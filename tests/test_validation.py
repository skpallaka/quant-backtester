import pandas as pd
import pytest

from quant_backtester.engine.validation import time_based_split, walk_forward_splits


def test_split_is_chronological_not_shuffled(synthetic_ohlcv):
    train, test = time_based_split(synthetic_ohlcv, test_size=0.2)
    assert train.index.max() < test.index.min()


def test_split_sizes_roughly_match_requested_fraction(synthetic_ohlcv):
    train, test = time_based_split(synthetic_ohlcv, test_size=0.2)
    assert len(train) + len(test) == len(synthetic_ohlcv)
    assert len(test) / len(synthetic_ohlcv) == pytest.approx(0.2, abs=0.01)


def test_split_rejects_unsorted_data(synthetic_ohlcv):
    with pytest.raises(ValueError):
        time_based_split(synthetic_ohlcv.iloc[::-1], test_size=0.2)


def test_split_rejects_invalid_test_size(synthetic_ohlcv):
    with pytest.raises(ValueError):
        time_based_split(synthetic_ohlcv, test_size=1.5)


@pytest.fixture
def multi_year_ohlcv(synthetic_ohlcv):
    dates = pd.bdate_range("2019-01-01", "2022-12-31")
    reps = -(-len(dates) // len(synthetic_ohlcv))
    values = pd.concat([synthetic_ohlcv] * reps).iloc[: len(dates)].to_numpy()
    return pd.DataFrame(values, index=dates, columns=synthetic_ohlcv.columns)


def test_walk_forward_train_always_strictly_before_test(multi_year_ohlcv):
    splits = walk_forward_splits(multi_year_ohlcv, first_test_year=2020)
    assert [year for year, _, _ in splits] == [2020, 2021, 2022]
    for year, train, test in splits:
        assert train.index.max() < test.index.min()
        assert test.index.min().year == year and test.index.max().year == year


def test_walk_forward_expanding_window_grows(multi_year_ohlcv):
    splits = walk_forward_splits(multi_year_ohlcv, first_test_year=2020)
    train_sizes = [len(train) for _, train, _ in splits]
    assert train_sizes == sorted(train_sizes) and len(set(train_sizes)) == len(train_sizes)
    assert all(train.index.min() == multi_year_ohlcv.index.min() for _, train, _ in splits)


def test_walk_forward_rolling_window_only_uses_last_n_years(multi_year_ohlcv):
    for year, train, _ in walk_forward_splits(multi_year_ohlcv, first_test_year=2021, train_years=1):
        assert train.index.min().year == year - 1


def test_walk_forward_test_years_dont_overlap(multi_year_ohlcv):
    splits = walk_forward_splits(multi_year_ohlcv, first_test_year=2020)
    seen = set()
    for _, _, test in splits:
        assert seen.isdisjoint(test.index)
        seen.update(test.index)


def test_walk_forward_skips_years_without_data(multi_year_ohlcv):
    splits = walk_forward_splits(multi_year_ohlcv, first_test_year=2019, last_test_year=2025)
    # 2019 has no prior training data; 2023-2025 have no test data.
    assert [year for year, _, _ in splits] == [2020, 2021, 2022]


def test_walk_forward_rejects_unsorted_data(multi_year_ohlcv):
    with pytest.raises(ValueError):
        walk_forward_splits(multi_year_ohlcv.iloc[::-1], first_test_year=2020)
