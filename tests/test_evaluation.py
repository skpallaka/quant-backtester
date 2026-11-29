import pytest

from quant_backtester.engine.strategy import BuyAndHoldStrategy
from quant_backtester.evaluation import buy_and_hold_returns, evaluate


def test_buy_and_hold_benchmark_scores_zero_excess_against_itself(synthetic_ohlcv):
    benchmark = buy_and_hold_returns(synthetic_ohlcv)
    result = evaluate(synthetic_ohlcv, BuyAndHoldStrategy(), benchmark)
    assert result["excess_sharpe"] == pytest.approx(0.0)
    assert result["p_vs_buy_hold"] == 1.0
    assert result["total_return"] == pytest.approx(result["bh_total_return"])


def test_evaluate_reports_expected_fields(synthetic_ohlcv):
    benchmark = buy_and_hold_returns(synthetic_ohlcv)
    result = evaluate(synthetic_ohlcv, BuyAndHoldStrategy(), benchmark)
    for key in ("sharpe", "p_value", "ci_lower", "block_ci_lower", "bh_sharpe", "p_vs_buy_hold", "time_in_market"):
        assert key in result
    assert 0.0 <= result["time_in_market"] <= 1.0
