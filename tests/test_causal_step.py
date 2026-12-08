"""G-140: nedensellik tek adım motoru (X → Y koşullu olasılık)."""

import numpy as np
import pandas as pd
import pytest

from vela.causal import step


def _panel(n=1500, seed=0, link=0.0):
    """İki sembol: B'nin ertesi gün getirisi A'nın bugünkü getirisine `link` ile bağlı."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2010-01-04", periods=n)
    ra = rng.normal(0, 0.01, n)
    rb = rng.normal(0, 0.01, n)
    rb[1:] += link * ra[:-1]
    flag = np.zeros(n)
    flag[::50] = 1.0
    return pd.DataFrame({"close:A": 100 * np.cumprod(1 + ra), "close:B": 100 * np.cumprod(1 + rb),
                         "olay:X": flag}, index=days)


def test_event_uses_only_past_data():
    panel = _panel()
    cut = panel.index[900]
    full = step.event(panel, "close:A", direction="down", quantile=0.1, window=252)
    changed = panel.copy()
    changed.loc[changed.index > cut, "close:A"] *= 3.0
    partial = step.event(changed, "close:A", direction="down", quantile=0.1, window=252)
    pd.testing.assert_series_equal(full.loc[:cut], partial.loc[:cut])


def test_event_needs_full_window_and_hits_about_the_quantile():
    panel = _panel()
    ev = step.event(panel, "close:A", direction="down", quantile=0.1, window=252)
    assert ev.iloc[:252].isna().all()
    rate = ev.dropna().mean()
    assert 0.06 < rate < 0.14


def test_calendar_event_column_is_its_flag():
    panel = _panel()
    ev = step.event(panel, "olay:X")
    assert ev.sum() == panel["olay:X"].sum()


def test_outcome_lag_must_be_at_least_one_day():
    with pytest.raises(ValueError):
        step.outcome(_panel(), "B", lag=(0, 1))


def test_outcome_is_forward_return_sign():
    panel = _panel()
    out = step.outcome(panel, "B", lag=(1, 3), direction="up")
    close = panel["close:B"]
    expected = (close.shift(-3) / close - 1) > 0
    day = panel.index[100]
    assert bool(out[day]) == bool(expected[day])
    assert out.iloc[-3:].isna().all()


def test_market_adjusted_outcome_subtracts_index():
    panel = _panel()
    panel["close:B"] = panel["close:A"] * 1.0  # B = piyasa ile aynı → arındırılmış getiri 0
    out = step.outcome(panel, "B", lag=(1, 1), direction="up", market="A")
    assert out.dropna().sum() == 0


def test_strong_link_is_detected_with_small_p_value():
    panel = _panel(link=0.8, seed=1)
    res = step.run_step(panel, "close:A", "B", direction="down", quantile=0.1, lag=(1, 1), outcome_direction="down")
    assert res["n"] >= 80
    assert res["p_cond"] > res["base_rate"] + 0.15
    assert res["ci"][0] <= res["p_cond"] <= res["ci"][1]
    assert res["p_value"] < 0.01


def test_no_link_is_not_significant():
    panel = _panel(link=0.0, seed=2)
    res = step.run_step(panel, "close:A", "B", direction="down", quantile=0.1, lag=(1, 1), outcome_direction="down")
    assert res["p_value"] > 0.05
    assert abs(res["lift"]) < 0.15


def test_overlapping_windows_are_not_double_counted():
    panel = _panel()
    ev = pd.Series(1.0, index=panel.index)  # her gün olay
    res = step.stats(ev, step.outcome(panel, "B", lag=(1, 5)))
    assert res["n"] <= len(panel) // 5 + 1


def test_small_sample_is_flagged():
    panel = _panel(n=400)
    res = step.run_step(panel, "olay:X", "B", lag=(1, 1))
    assert res["n"] < 30
    assert res["yetersiz"] is True


def test_wilson_interval_known_value():
    low, high = step.wilson(50, 100)
    assert low == pytest.approx(0.4038, abs=1e-3)
    assert high == pytest.approx(0.5962, abs=1e-3)


def test_level_columns_are_refused_for_prices():
    with pytest.raises(ValueError):
        step.event(_panel(), "close:A", kind="level")


def test_holiday_at_window_end_gives_no_outcome():
    panel = _panel()
    holiday = panel.index[200]
    panel.loc[holiday, "close:B"] = np.nan
    out = step.outcome(panel, "B", lag=(1, 1))
    assert np.isnan(out[panel.index[199]])
    assert not np.isnan(out[panel.index[198]])


def test_analytic_p_value_is_always_reported_and_used_when_no_permutations():
    """G-143: tarama ve FDR için normal yaklaşımı; kaydırma testi ayrıca."""
    panel = _panel(link=0.8, seed=1)
    ev = step.event(panel, "close:A", direction="down")
    out = step.outcome(panel, "B", direction="down")
    full = step.stats(ev, out)
    fast = step.stats(ev, out, permutations=0)
    assert 0 <= full["p_analytic"] <= 1 and full["p_analytic"] < 0.01
    assert fast["p_value"] == fast["p_analytic"] == full["p_analytic"]
