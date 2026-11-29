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
            # .to_numpy(): RangeIndex'li seri tarih indeksine hizalanınca bütün kapanışlar NaN oluyordu.
            "close": 100.0 + pd.Series(range(len(dates))).to_numpy() * 0.01,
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


def make_prices(seed=3):
    import numpy as np

    dates = pd.bdate_range("2015-01-01", "2022-12-31")
    close = 100 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0.0004, 0.01, len(dates))))
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1000}, index=dates)


def test_no_lookahead_test_uses_real_prices():
    """Var olan testteki fiyat verisi gerçekten dolu (önceden bütün kapanışlar NaN'di)."""
    dates = pd.date_range(start="2015-01-01", end="2022-12-31", freq="B")
    close = 100.0 + pd.Series(range(len(dates))).to_numpy() * 0.01
    assert not pd.isna(close).any()


def test_fixed_model_equals_continuous_backtest_over_test_days():
    """Sabit modelde birleşik eğri, test dönemi boyunca tek bir backtest'le bit bit aynıdır (G-050 incelemesi)."""
    import numpy as np

    from stratlab.engine.backtest import run_backtest

    prices = make_prices()
    model = FixedModel("ma_crossover", {"fast": 20, "slow": 50})
    res = walk_forward(prices, model, walk_forward_splits(prices.index), cost_bps=10.0)
    test_days = res["equity"].index
    expected = run_backtest(prices["close"].loc[test_days], model.positions(prices, model.params).loc[test_days], 10.0)
    assert np.array_equal(res["equity"].to_numpy(), expected["equity"].to_numpy())
    assert res["table"]["getiri"].notna().all()
    assert (1 + res["table"]["getiri"]).prod() == pytest.approx(res["equity"].iloc[-1])
    assert (1 + res["table"]["bench_total_return"]).prod() == pytest.approx(
        prices["close"].loc[test_days[-1]] / prices["close"].loc[test_days[0]]
    )
    assert res["table"]["params"].tolist() == [{"fast": 20, "slow": 50}] * 5


def test_return_on_window_boundary_day_is_kept():
    """Pencere sınırındaki günün fiyat hareketi, tutulan pozisyonla kazanılır (kaybolmaz)."""

    class AlwaysLong:
        def fit(self, train_prices):
            return {}

        def positions(self, prices, params):
            return pd.Series(1, index=prices.index)

    prices = make_prices()
    splits = walk_forward_splits(prices.index)
    second_start = splits[1][1][0]
    prices.loc[second_start:, ["open", "high", "low", "close"]] *= 1.10  # ikinci pencerenin ilk günü %10 sıçrama
    res = walk_forward(prices, AlwaysLong(), splits, cost_bps=10.0)
    first_test_day = splits[0][1][0]
    # Her zaman alımda: sermaye = (1 − giriş maliyeti) × fiyatın test boyunca değişimi; sıçrama dahil.
    expected = (1 - 0.001) * prices["close"].loc[res["equity"].index[-1]] / prices["close"].loc[first_test_day]
    assert res["equity"].iloc[-1] == pytest.approx(expected)
    assert res["table"].loc[1, "getiri"] == pytest.approx(res["table"].loc[1, "bench_total_return"])


def test_overlapping_test_windows_raise():
    prices = make_prices()
    splits = walk_forward_splits(prices.index, train_years=3, test_years=2, step_years=1)
    with pytest.raises(ValueError):
        walk_forward(prices, FixedModel("macd", {}), splits)


def test_gap_between_test_windows_is_spent_in_cash():
    """step_years > test_years: pencereler arası günlerde nakitte durulur; eğri sadece test günlerini içerir."""
    prices = make_prices()
    splits = walk_forward_splits(prices.index, train_years=2, test_years=1, step_years=2)
    res = walk_forward(prices, FixedModel("ma_crossover", {"fast": 20, "slow": 50}), splits)
    assert len(res["equity"]) == sum(len(test_idx) for _, test_idx in splits)

