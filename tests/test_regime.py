"""Piyasa rejimi (07.12): yükseliş, düşüş, yatay; geleceğe bakmadan, sonucu elle bilinen serilerle."""

import numpy as np
import pandas as pd
import pytest

from vela.metrics.regime import (
    DOWN, FLAT, UP, market_regime, raw_regime, regime_breakdown, regime_segments,
)

INDEX = pd.bdate_range("2020-01-01", periods=600, name="date")


def line(start: float, daily: float, n: int = 600) -> pd.Series:
    """Her gün sabit oranla değişen fiyat (daily=0.001 → günde %0,1)."""
    return pd.Series(start * (1 + daily) ** np.arange(n), index=INDEX[:n])


def test_steady_rise_is_up_after_warmup():
    regimes = market_regime(line(100, 0.001))
    # 200 günlük ortalama ve 20 günlük eğimi için 219 gün gerekir; öncesi rejimsiz.
    assert regimes.iloc[:219].isna().all()
    assert (regimes.iloc[230:] == UP).all()


def test_steady_fall_is_down():
    assert (market_regime(line(100, -0.001)).iloc[230:] == DOWN).all()


def test_flat_price_is_sideways():
    assert (market_regime(line(100, 0.0)).iloc[230:] == FLAT).all()


def test_price_above_but_average_flat_is_sideways():
    # Ortalama düz (eğim %1'in altında), fiyat üstünde: trend yok sayılır.
    close = line(100, 0.0)
    close.iloc[-30:] = 103.0
    raw = raw_regime(close)
    assert raw.iloc[-1] == FLAT


def test_no_lookahead_future_change_does_not_alter_past():
    close = line(100, 0.001)
    before = market_regime(close)
    changed = close.copy()
    changed.iloc[400:] = changed.iloc[400:] * 0.3  # gelecekte çöküş
    after = market_regime(changed)
    pd.testing.assert_series_equal(before.iloc[:400], after.iloc[:400])


def test_switch_needs_five_confirming_days():
    # Ham rejim 4 gün değişip geri dönerse rejim değişmez; 5 gün sürerse 5. gün değişir.
    raw = pd.Series([UP] * 10 + [DOWN] * 4 + [UP] * 5 + [DOWN] * 6, index=INDEX[:25], dtype=object)
    from vela.metrics.regime import confirmed
    result = confirmed(raw, days=5)
    assert list(result.iloc[:19]) == [UP] * 19
    assert list(result.iloc[19:23]) == [UP] * 4  # 4 gün: henüz onaylanmadı
    assert list(result.iloc[23:]) == [DOWN] * 2  # 5. günden itibaren düşüş


def test_segments_join_consecutive_days():
    regimes = pd.Series([None, UP, UP, DOWN, DOWN, DOWN, FLAT], index=INDEX[:7], dtype=object)
    segments = regime_segments(regimes)
    assert segments == [
        {"regime": UP, "start": "2020-01-02", "end": "2020-01-03"},
        {"regime": DOWN, "start": "2020-01-06", "end": "2020-01-08"},
        {"regime": FLAT, "start": "2020-01-09", "end": "2020-01-09"},
    ]


def test_breakdown_returns_per_regime():
    index = INDEX[:7]
    regimes = pd.Series([UP, UP, UP, DOWN, DOWN, FLAT, FLAT], index=index, dtype=object)
    equity = pd.Series([1.0, 1.1, 1.21, 1.21, 1.21, 1.1495, 1.1495], index=index)
    benchmark = pd.Series([1.0, 1.05, 1.05, 0.945, 0.8505, 0.8505, 0.8505], index=index)
    positions = pd.Series([1, 1, 1, 0, 0, 1, 0], index=index)
    rows = {row["regime"]: row for row in regime_breakdown(equity, benchmark, regimes, positions)}
    # Bir günün getirisi, o günden önceki kapanışta bilinen rejime yazılır (geleceğe bakmaz):
    # 2.–4. günün getirisi yükselişe (1.–3. gün yükseliş), 5.–6. gününki düşüşe, 7. gününki yataya.
    assert rows[UP]["days"] == 3
    assert rows[UP]["strategy_return"] == pytest.approx(0.21)
    assert rows[UP]["benchmark_return"] == pytest.approx(1.05 * 0.9 - 1)
    assert rows[DOWN]["days"] == 2
    assert rows[DOWN]["strategy_return"] == pytest.approx(-0.05)
    assert rows[DOWN]["benchmark_return"] == pytest.approx(-0.1)
    assert rows[FLAT]["days"] == 1
    assert rows[FLAT]["strategy_return"] == pytest.approx(0.0)
    # Pozisyonda geçen günlerin payı (günün başındaki pozisyon).
    assert rows[UP]["in_market"] == pytest.approx(1.0)
    assert rows[DOWN]["in_market"] == pytest.approx(0.0)
    assert rows[FLAT]["in_market"] == pytest.approx(1.0)
    assert sum(row["share"] for row in rows.values()) == pytest.approx(1.0)


def test_breakdown_lists_all_three_regimes_in_order_even_if_missing():
    index = INDEX[:3]
    regimes = pd.Series([UP, UP, UP], index=index, dtype=object)
    equity = pd.Series([1.0, 1.1, 1.2], index=index)
    rows = regime_breakdown(equity, equity, regimes, pd.Series(1, index=index))
    assert [row["regime"] for row in rows] == [UP, DOWN, FLAT]
    assert rows[1]["days"] == 0 and rows[1]["strategy_return"] is None
