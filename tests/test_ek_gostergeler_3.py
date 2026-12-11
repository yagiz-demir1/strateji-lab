"""11.12 (Yağız, G-230): üçüncü gösterge paketi (15 gösterge).

PPO, TRIX, Ultimate osilatör, Vortex, Chaikin osilatörü, Force endeksi, Choppiness, Ulcer endeksi, Coppock eğrisi,
Fisher dönüşümü, Elder Ray, Connors RSI, ALMA, ZLEMA, McGinley Dinamik. Her biri elle hesaplanan küçük örnekle
denetlenir. Geleceğe bakmama testi (test_no_lookahead.py) kayıttaki her göstergeyi kendiliğinden kapsar.
"""

import json
import math

import numpy as np
import pandas as pd
import pytest

from vela.indicators import registry
from vela.indicators.extra import (
    ad_line, alma, chaikin_osc, choppiness, connors_rsi, coppock, elder_ray, fisher, force_index, mcginley, ppo,
    trix, ulcer, ultimate, vortex, wma, zlema,
)
from vela.indicators.formula import evaluate, parse_formula
from vela.indicators.moving_averages import ema
from vela.indicators.rsi import rsi
from vela.web.app import STATIC_DIR

NEW = {"ppo", "trix", "ultimate", "vortex", "chaikin_osc", "force", "chop", "ulcer", "coppock", "fisher", "elder",
       "crsi", "alma", "zlema", "mcginley"}


def _prices(n=300, seed=11, start="2024-01-01"):
    rng = np.random.default_rng(seed)
    close = 100 + rng.normal(0, 1, n).cumsum()
    spread = np.abs(rng.normal(0.5, 0.2, n))
    return pd.DataFrame({"open": close, "high": close + spread, "low": close - spread, "close": close,
                         "volume": rng.integers(1000, 5000, n).astype(float)},
                        index=pd.bdate_range(start, periods=n))


def test_new_indicators_are_registered_with_titles_and_numeric_params():
    assert NEW <= set(registry.names())
    for name in NEW:
        definition = registry.get(name)
        assert definition.title and definition.display in ("fiyat", "panel") and definition.outputs
        for spec in definition.param_specs.values():
            assert spec["type"] in ("int", "float") and spec["min"] <= spec["default"] <= spec["max"]


@pytest.mark.parametrize("name", sorted(NEW))
def test_registry_computes_each_new_indicator(name):
    prices = _prices()
    result = registry.compute(name, prices)
    assert list(result.columns) == registry.get(name).outputs
    assert result.iloc[-1].notna().all()
    assert np.isfinite(result.dropna().to_numpy()).all()


def test_titles_have_english_translations():
    exact = json.loads((STATIC_DIR / "i18n" / "en.json").read_text(encoding="utf-8"))["exact"]
    for name in NEW:
        assert registry.get(name).title in exact, name


def test_ppo_is_percent_macd():
    close = _prices()["close"]
    result = ppo(close, 12, 26, 9)
    slow = ema(close, 26)
    expected = 100 * (ema(close, 12) - slow) / slow
    assert result["ppo"].to_numpy() == pytest.approx(expected.to_numpy())
    assert result["signal"].to_numpy() == pytest.approx(ema(expected, 9).to_numpy())
    assert result["hist"].iloc[-1] == pytest.approx(result["ppo"].iloc[-1] - result["signal"].iloc[-1])


def test_trix_is_rate_of_change_of_triple_ema():
    close = _prices()["close"]
    triple = ema(ema(ema(close, 15), 15), 15)
    result = trix(close, 15, 9)
    assert result["trix"].iloc[-1] == pytest.approx(100 * (triple.iloc[-1] / triple.iloc[-2] - 1))
    # Tam düz seride sıfır
    assert trix(pd.Series([5.0] * 60), 15, 9)["trix"].dropna().abs().max() == pytest.approx(0.0)


def test_ultimate_oscillator_hand_example():
    # Önceki kapanış her zaman aralığın içinde; kapanış hep en yüksekte → alım baskısı = gerçek aralık → 100
    n = 40
    close = pd.Series(np.arange(10.0, 10.0 + n))
    high, low = close, close - 2
    assert ultimate(high, low, close, 7, 14, 28).iloc[-1] == pytest.approx(100.0)
    # Düşüşte kapanış hep en düşükte (önceki kapanış aralığın içinde) → alım baskısı 0 → 0
    falling = close[::-1].reset_index(drop=True)
    assert ultimate(falling + 2, falling, falling, 7, 14, 28).iloc[-1] == pytest.approx(0.0, abs=1e-9)
    assert ultimate(high, low, close, 7, 14, 28).iloc[:28].isna().all()


def test_vortex_on_a_steady_uptrend():
    # Her mum öncekinden 1 yukarıda, aralık 2: VM+ = |Y − önceki D| = 3, VM− = |D − önceki Y| = 1, TR = 2
    close = pd.Series(np.arange(10.0, 40.0))
    result = vortex(close + 1, close - 1, close, 14)
    assert result["vi_plus"].iloc[-1] == pytest.approx(1.5)
    assert result["vi_minus"].iloc[-1] == pytest.approx(0.5)
    assert result.iloc[:14].isna().all().all()


def test_chaikin_oscillator_is_ema_difference_of_ad_line():
    prices = _prices()
    line = ad_line(prices["high"], prices["low"], prices["close"], prices["volume"])
    result = chaikin_osc(prices["high"], prices["low"], prices["close"], prices["volume"], 3, 10)
    assert result.iloc[-1] == pytest.approx((ema(line, 3) - ema(line, 10)).iloc[-1])


def test_force_index():
    close = pd.Series([10.0, 11.0, 10.5])
    volume = pd.Series([100.0, 200.0, 400.0])
    raw = force_index(close, volume, 1)  # 1 mumluk: değişim × hacim
    assert np.isnan(raw.iloc[0])
    assert list(raw.iloc[1:]) == pytest.approx([200.0, -200.0])


def test_choppiness_is_100_in_a_flat_range_and_low_in_a_trend():
    flat = pd.Series([10.0] * 30)
    chop = choppiness(flat + 1, flat - 1, flat, 14)  # her mum aralığı tam kaplıyor: Σ TR = 14·2, aralık 2
    assert chop.iloc[-1] == pytest.approx(100 * math.log10(14) / math.log10(14))
    trend = pd.Series(np.arange(0.0, 30.0) * 5)
    assert choppiness(trend + 1, trend - 1, trend, 14).iloc[-1] < 38.2


def test_ulcer_index_hand_example():
    close = pd.Series([100.0, 90.0, 80.0])
    # Pencere 2: son mum: tepe 90 → %-11.11; önceki mum: tepe 100 → %-10 → √((10² + 11.11²)/2)
    value = ulcer(close, 2).iloc[-1]
    assert value == pytest.approx(math.sqrt((10 ** 2 + (100 * 10 / 90) ** 2) / 2))
    assert ulcer(pd.Series(np.arange(1.0, 40.0)), 14).iloc[-1] == pytest.approx(0.0)  # hep zirvede


def test_coppock_is_wma_of_two_rocs():
    close = _prices()["close"]
    rocs = 100 * (close / close.shift(14) - 1) + 100 * (close / close.shift(11) - 1)
    assert coppock(close, 14, 11, 10).iloc[-1] == pytest.approx(wma(rocs, 10).iloc[-1])


def test_fisher_transform_is_positive_near_the_top_and_trigger_lags():
    rising = pd.Series(np.arange(1.0, 50.0))
    result = fisher(rising + 0.5, rising - 0.5, 9)
    assert result["fisher"].iloc[-1] > 1.5
    assert result["trigger"].iloc[-1] == pytest.approx(result["fisher"].iloc[-2])
    falling = fisher(-rising + 0.5, -rising - 0.5, 9)
    assert falling["fisher"].iloc[-1] < -1.5


def test_elder_ray():
    prices = _prices()
    result = elder_ray(prices["high"], prices["low"], prices["close"], 13)
    base = ema(prices["close"], 13)
    assert result["bull"].iloc[-1] == pytest.approx(prices["high"].iloc[-1] - base.iloc[-1])
    assert result["bear"].iloc[-1] == pytest.approx(prices["low"].iloc[-1] - base.iloc[-1])


def test_connors_rsi_parts():
    close = pd.Series([10.0, 11, 12, 13, 12, 12, 11, 10, 11, 12, 13, 14, 15, 14, 13, 14, 15, 16, 17, 18])
    streak = pd.Series([0.0, 1, 2, 3, -1, 0, -1, -2, 1, 2, 3, 4, 5, -1, -2, 1, 2, 3, 4, 5])
    returns = close.pct_change()
    last = returns.iloc[-1]
    previous = returns.iloc[-6:-1]  # pencere 5: son 5 getiriden küçük olanların oranı
    rank = 100 * (previous < last).sum() / 5
    expected = (rsi(close, 3).iloc[-1] + rsi(streak, 2).iloc[-1] + rank) / 3
    assert connors_rsi(close, 3, 2, 5).iloc[-1] == pytest.approx(expected)


def test_alma_on_a_line_and_weights():
    line = pd.Series(np.arange(0.0, 30.0))
    n, offset, sigma = 9, 0.85, 6
    m, s = offset * (n - 1), n / sigma
    w = np.exp(-((np.arange(n) - m) ** 2) / (2 * s * s))
    expected = float(np.dot(w, line.iloc[-n:]) / w.sum())
    assert alma(line, n, offset, sigma).iloc[-1] == pytest.approx(expected)
    assert alma(line, n, offset, sigma).iloc[:n - 1].isna().all()


def test_zlema_has_no_lag_on_a_line():
    line = pd.Series(np.arange(0.0, 200.0))
    assert zlema(line, 21).iloc[-1] == pytest.approx(line.iloc[-1], abs=0.01)  # EMA ~10 geride kalırdı
    assert line.iloc[-1] - ema(line, 21).iloc[-1] > 5


def test_mcginley_starts_with_sma_and_follows_price():
    close = pd.Series([10.0, 10, 10, 10, 12])
    result = mcginley(close, 4)
    assert result.iloc[:3].isna().all()
    assert result.iloc[3] == pytest.approx(10.0)
    assert result.iloc[4] == pytest.approx(10 + 2 / (4 * (12 / 10) ** 4))


def test_invalid_parameters_are_rejected():
    close = _prices(60)["close"]
    with pytest.raises(ValueError):
        ppo(close, 26, 12, 9)  # hızlı yavaştan uzun olamaz
    with pytest.raises(ValueError):
        alma(close, 9, 1.5, 6)  # offset 0–1
    with pytest.raises(ValueError):
        ultimate(close + 1, close - 1, close, 28, 14, 7)  # kısa < orta < uzun


def test_coppock_accepts_rocs_in_any_order():
    close = _prices()["close"]
    assert coppock(close, 11, 14, 10).iloc[-1] == pytest.approx(coppock(close, 14, 11, 10).iloc[-1])


def test_mcginley_skips_missing_and_zero_closes():
    result = mcginley(pd.Series([10.0, 10, 10, 10, np.nan, 12, 0.0, 12]), 4)
    assert np.isnan(result.iloc[4])
    assert result.iloc[5] == pytest.approx(10 + 2 / (4 * (12 / 10) ** 4))
    assert np.isfinite(result.iloc[6:]).all()


def test_fisher_restarts_after_a_gap():
    rising = pd.Series(np.arange(1.0, 40.0))
    gap = rising.copy()
    gap.iloc[10] = np.nan
    after = fisher(gap + 0.5, gap - 0.5, 5)["fisher"]
    fresh = fisher(rising.iloc[11:] + 0.5, rising.iloc[11:] - 0.5, 5)["fisher"]
    assert after.iloc[11:].to_numpy() == pytest.approx(fresh.to_numpy(), nan_ok=True)


def test_new_indicators_work_in_formulas():
    prices = _prices()
    signal = evaluate(parse_formula("crsi(3, 2, 100) < 20 and close > zlema(20) and vortex(column='vi_plus') > 1"),
                      prices)
    assert signal.dtype == bool and len(signal) == len(prices)
