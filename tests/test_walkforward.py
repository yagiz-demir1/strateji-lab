import pandas as pd
import pytest
from stratlab.validation.walkforward import walk_forward_splits, FixedModel, walk_forward


def test_walk_forward_splits():
    """Eğitim ve test pencerelerinin doğru ayrıldığını ve çakışmadığını test eder."""
    dates = pd.date_range(start="2015-01-01", end="2022-12-31", freq="B")
    splits = walk_forward_splits(dates, train_years=3, test_years=1, step_years=1)

    # 2015-17/18, 16-18/19, 17-19/20, 18-20/21, 19-21/22 -> 5 pencere
    assert len(splits) == 5

    for train_idx, test_idx in splits:
        assert len(train_idx.intersection(test_idx)) == 0
        assert test_idx[0] > train_idx[-1]
        # Eğitim 3 yıl sürmeli (yaklaşık)
        assert train_idx.max().year - train_idx.min().year + 1 == 3


class SpyModel:
    """Fit çağrılarındaki veri sınırlarını kaydeden sahte model."""

    def __init__(self, strategy_name: str, params: dict):
        self.strategy_name = strategy_name
        self.params = params
        self.fit_calls = []

    def fit(self, train_prices: pd.DataFrame) -> dict:
        self.fit_calls.append(train_prices.index.max())
        return self.params

    def positions(self, prices: pd.DataFrame, params: dict) -> pd.Series:
        from stratlab.strategies.registry import get as get_strategy

        strat_func = get_strategy(self.strategy_name).func
        return strat_func(prices, **params)


def test_no_lookahead_and_walk_forward():
    """fit fonksiyonunun test dönemini görmediğini ve birleşik eğrinin doğru oluştuğunu test eder."""
    dates = pd.date_range(start="2015-01-01", end="2022-12-31", freq="B")
    df = pd.DataFrame(
        {
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.0 + pd.Series(range(len(dates))) * 0.01,
            "volume": 1000,
        },
        index=dates,
    )

    splits = walk_forward_splits(dates, train_years=3, test_years=1, step_years=1)
    spy = SpyModel("ma_crossover", {"fast": 10, "slow": 30})

    res = walk_forward(df, spy, splits, cost_bps=10.0)

    for i, (train_idx, test_idx) in enumerate(splits):
        max_train_date = train_idx.max()
        test_start_date = test_idx[0]
        assert spy.fit_calls[i] == max_train_date
        assert max_train_date < test_start_date

    total_test_len = sum(len(test_idx) for _, test_idx in splits)
    assert len(res["equity"]) == total_test_len

    assert "table" in res
    assert "bench_total_return" in res["table"].columns
    # Pencere tablosunda 5 satır olmalı
    assert len(res["table"]) == 5
