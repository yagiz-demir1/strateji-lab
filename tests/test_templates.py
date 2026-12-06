"""G-129: hazır stratejiler; her şablon yerleşik stratejiyle aynı pozisyonları verir (varsayılan parametrelerle)."""

import numpy as np
import pandas as pd
import pytest

import stratlab.indicators.builtin  # noqa: F401  (yerleşik göstergeler kayda girer)
from stratlab.forward.journal import DEFAULT_PARAMS
from stratlab.strategies.python_strategy import compile_strategy, lookahead_dates
from stratlab.strategies.sandbox import check_code
from stratlab.strategies.templates import TEMPLATES, template_list
from stratlab.ui.params import build_strategy

BUILTIN = {  # şablon → yerleşik strateji adı
    "ortalama-kesisimi": "ma_crossover",
    "rsi-donusu": "rsi_reversion",
    "momentum-12-1": "momentum_12_1",
    "bollinger-kirilimi": "bollinger_breakout",
    "macd": "macd",
}


@pytest.fixture(scope="module")
def prices():
    rng = np.random.default_rng(11)
    n = 900
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.018, n)))
    index = pd.bdate_range("2020-01-01", periods=n)
    return pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99, "close": close,
                         "volume": 1000.0}, index=index)


def test_keys_are_unique_and_every_builtin_has_a_template():
    keys = [item["key"] for item in TEMPLATES]
    assert len(set(keys)) == len(keys) == 5
    assert set(BUILTIN) == set(keys)
    assert all(item["title"] and item["description"] and item["code"] for item in template_list())


@pytest.mark.parametrize("item", TEMPLATES, ids=[item["key"] for item in TEMPLATES])
def test_template_matches_the_builtin_strategy(item, prices):
    check_code(item["code"])
    strategy = compile_strategy(item["code"])
    builtin = build_strategy(BUILTIN[item["key"]], DEFAULT_PARAMS[BUILTIN[item["key"]]])
    expected = builtin(prices["close"])
    got = strategy.positions(prices)
    assert got.sum() > 0  # örnek veride en az bir gün içeride
    np.testing.assert_array_equal(got.to_numpy(), expected.to_numpy())
    assert lookahead_dates(strategy, prices) == []
