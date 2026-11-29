"""G-060 kabul testi: parametre taraması ve optimizasyonlu kayan pencere (Claude yazdı, 29.11).

Görevin "Bitme şartı" bölümünden önceden yazıldı. Ajan bu dosyayı değiştiremez; kodu bu testleri de geçmeli.
`validation/sweep.py` yazılana kadar bütün dosya atlanır.
"""

import math

import numpy as np
import pandas as pd
import pytest

sweep = pytest.importorskip("stratlab.validation.sweep")

import stratlab.strategies  # noqa: E402,F401  (yerleşik stratejiler kayda girer)
from stratlab.engine.backtest import run_backtest  # noqa: E402
from stratlab.metrics.basic import sharpe  # noqa: E402
from stratlab.results.db import count_trials  # noqa: E402
from stratlab.strategies import registry  # noqa: E402
from stratlab.validation.walkforward import walk_forward, walk_forward_splits  # noqa: E402

SMALL_GRID = {"fast": [8, 12], "slow": [21, 26], "signal": [9]}  # 4 kombinasyon


def prices(seed=60, years=6):
    rng = np.random.default_rng(seed)
    index = pd.bdate_range("2016-01-04", periods=252 * years, name="date")
    close = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0002, 0.012, len(index)))), index=index)
    return pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99, "close": close, "volume": 1.0})


def test_default_grids_from_task():
    assert sweep.DEFAULT_GRIDS == {
        "ma_crossover": {"fast": [10, 20, 50], "slow": [100, 150, 200], "ma_type": ["sma", "ema"]},
        "rsi_reversion": {"window": [7, 14, 21], "low": [20, 30], "high": [70, 80]},
        "momentum_12_1": {"lookback": [126, 252], "skip": [5, 21]},
        "bollinger_breakout": {"window": [10, 20, 40], "k": [1.5, 2.0, 2.5]},
        "macd": {"fast": [8, 12], "slow": [21, 26], "signal": [5, 9]},
    }


@pytest.mark.parametrize(("strategy", "count"), [
    ("macd", 8), ("ma_crossover", 18), ("rsi_reversion", 12), ("momentum_12_1", 4), ("bollinger_breakout", 9),
])
def test_param_grid_sizes(strategy, count):
    combos = sweep.param_grid(strategy)
    assert len(combos) == count
    assert len({tuple(sorted(c.items())) for c in combos}) == count  # tekrar yok
    assert combos == sweep.param_grid(strategy)  # sabit sıra
    assert all(set(c) == set(sweep.DEFAULT_GRIDS[strategy]) for c in combos)


def test_param_grid_skips_fast_not_below_slow():
    combos = sweep.param_grid("macd", {"fast": [10, 50], "slow": [20, 50]})
    assert sorted((c["fast"], c["slow"]) for c in combos) == [(10, 20), (10, 50)]


@pytest.mark.parametrize("grid", [{"window": [1]}, {"window": [14], "low": [-5.0]}])
def test_param_grid_out_of_bounds_raises(grid):
    with pytest.raises(ValueError):
        sweep.param_grid("rsi_reversion", grid)


def expected_best(train, strategy, grid, cost_bps):
    """Görevin tanımı: eğitim verisinde Sharpe'ı en yüksek kombinasyon; eşitlikte ızgara sırasında ilk; NaN en kötü."""
    best, best_value = None, -math.inf
    func = registry.get(strategy).func
    for params in sweep.param_grid(strategy, grid):
        equity = run_backtest(train["close"], func(train, **params), cost_bps=cost_bps)["equity"]
        value = sharpe(equity)
        value = -math.inf if value is None or math.isnan(value) else value
        if best is None or value > best_value:
            best, best_value = params, value
    return best


def test_fit_selects_best_training_sharpe_and_counts_trials():
    data = prices()
    model = sweep.OptimizedModel("macd", SMALL_GRID, cost_bps=10.0)
    train = data.iloc[:756]
    assert model.fit(train) == expected_best(train, "macd", SMALL_GRID, 10.0)
    assert model.trials == 4
    model.fit(data.iloc[252:1008])
    assert model.trials == 8
    params = {"fast": 8, "slow": 21, "signal": 9}
    pd.testing.assert_series_equal(model.positions(data, params), registry.get("macd").func(data, **params))


def test_optimized_walk_forward_trials_db_and_equity(tmp_path):
    data = prices()
    splits = walk_forward_splits(data.index, train_years=3, test_years=1, step_years=1)
    assert len(splits) >= 2
    db = tmp_path / "sonuclar.db"
    result = sweep.optimized_walk_forward(data, "macd", splits, grid=SMALL_GRID, cost_bps=10.0,
                                          db_path=str(db), ticker="DENEME")
    assert result["trials"] == len(splits) * 4
    assert count_trials(str(db), "gelistirme", source="tarama") == len(splits) * 4
    reference = walk_forward(data, sweep.OptimizedModel("macd", SMALL_GRID, cost_bps=10.0), splits, cost_bps=10.0)
    pd.testing.assert_series_equal(result["equity"], reference["equity"])
    assert list(result["table"]["params"]) == list(reference["table"]["params"])


def test_default_grid_trials_example():
    data = prices(years=8)
    splits = walk_forward_splits(data.index, train_years=3, test_years=1, step_years=1)[:5]
    assert sweep.optimized_walk_forward(data, "macd", splits)["trials"] == 40


def test_test_window_prices_do_not_change_selected_params():
    data = prices(seed=61)
    splits = walk_forward_splits(data.index, train_years=3, test_years=1, step_years=1)
    base = sweep.optimized_walk_forward(data, "macd", splits, grid=SMALL_GRID)
    first_test = splits[0][1]
    changed = data.copy()
    shock = pd.Series(1.0, index=data.index)
    shock.loc[first_test] = np.linspace(1.0, 3.0, len(first_test))  # sadece 1. test penceresi değişir
    for col in ("open", "high", "low", "close"):
        changed[col] = data[col] * shock
    other = sweep.optimized_walk_forward(changed, "macd", splits, grid=SMALL_GRID)
    # 1. pencerenin eğitimi değişmedi → aynı parametre seçilmeli
    assert base["table"]["params"].iloc[0] == other["table"]["params"].iloc[0]
