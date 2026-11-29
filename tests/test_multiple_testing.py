import numpy as np
import pytest

from quant_backtester.metrics.multiple_testing import (
    adjust_pvalues,
    excess_return_pvalue,
    expected_max_sharpe,
    mean_return_pvalue,
)

# The worked example from Benjamini & Hochberg (1995): 15 p-values, of which
# BH at q=0.05 rejects exactly the 4 smallest, and Bonferroni only 3.
BH_1995 = np.array([0.0001, 0.0004, 0.0019, 0.0095, 0.0201, 0.0278, 0.0298, 0.0344,
                    0.0459, 0.3240, 0.4262, 0.5719, 0.6528, 0.7590, 1.0000])


def test_bh_matches_published_example():
    assert (adjust_pvalues(BH_1995, "bh") <= 0.05).sum() == 4


def test_bonferroni_matches_published_example():
    assert (adjust_pvalues(BH_1995, "bonferroni") <= 0.05).sum() == 3


def test_holm_known_values_in_original_order():
    p = np.array([0.01, 0.04, 0.03, 0.005])
    # sorted: 0.005*4=0.02, 0.01*3=0.03, 0.03*2=0.06, 0.04*1=0.04 -> monotone 0.06
    assert adjust_pvalues(p, "holm") == pytest.approx([0.03, 0.06, 0.06, 0.02])


def test_bonferroni_caps_at_one():
    assert adjust_pvalues([0.5, 0.9], "bonferroni") == pytest.approx([1.0, 1.0])


def test_power_ordering_bonferroni_holm_bh():
    # Holm never rejects less than Bonferroni; BH never less than Holm; BY never more than BH.
    rng = np.random.default_rng(0)
    p = rng.uniform(0, 0.1, size=30)
    bonf, holm, bh, by = (adjust_pvalues(p, m) for m in ("bonferroni", "holm", "bh", "by"))
    assert np.all(holm <= bonf + 1e-12)
    assert np.all(bh <= holm + 1e-12)
    assert np.all(by >= bh - 1e-12)


def test_adjust_rejects_unknown_method():
    with pytest.raises(ValueError):
        adjust_pvalues([0.01], "fisher")


def test_adjust_empty():
    assert len(adjust_pvalues([], "holm")) == 0


def test_mean_return_pvalue_small_for_strong_positive_drift():
    rng = np.random.default_rng(3)
    assert mean_return_pvalue(rng.normal(0.002, 0.01, size=500)) < 0.01


def test_mean_return_pvalue_large_for_negative_drift():
    rng = np.random.default_rng(4)
    assert mean_return_pvalue(rng.normal(-0.002, 0.01, size=500)) > 0.99


def test_mean_return_pvalue_degenerate_inputs():
    assert mean_return_pvalue(np.array([])) == 1.0
    assert mean_return_pvalue(np.full(10, 0.001)) == 1.0


def test_excess_return_pvalue_beating_zero_is_not_beating_benchmark():
    # A strategy that is exactly the benchmark minus a small cost beats zero
    # on a rising asset but must NOT look like it beats the benchmark.
    rng = np.random.default_rng(5)
    benchmark = rng.normal(0.002, 0.01, size=500)
    strategy = benchmark - 0.0001
    assert mean_return_pvalue(strategy) < 0.05
    assert excess_return_pvalue(strategy, benchmark) == 1.0


def test_excess_return_pvalue_requires_aligned_lengths():
    with pytest.raises(ValueError):
        excess_return_pvalue(np.zeros(10), np.zeros(9))


def test_expected_max_sharpe_grows_with_trials_and_shrinks_with_data():
    assert expected_max_sharpe(55, 300) > expected_max_sharpe(5, 300)
    assert expected_max_sharpe(55, 3000) < expected_max_sharpe(55, 300)
    assert expected_max_sharpe(1, 300) == 0.0
