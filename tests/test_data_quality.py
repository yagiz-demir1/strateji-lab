"""Gerçek veri denemesi (06.12) bulguları: fiyat verisindeki birim kırılmaları, eksik açılışlar ve şüpheli günler.

`stratlab.data.quality.clean_prices(df) -> (df, notlar)`: kesin olan düzeltilir (birim kırılması, eksik açılış,
OHLC sınırları), şüpheli olan sadece notla bildirilir (tek günde büyük hareket, düz mumlar, uzun boşluk).
"""

import numpy as np
import pandas as pd
import pytest

from stratlab.data.quality import clean_prices


def frame(close, start="2004-12-20", open_=None):
    index = pd.bdate_range(start, periods=len(close), name="date")
    close = pd.Series(close, index=index, dtype=float)
    open_ = close.shift(1).fillna(close) if open_ is None else pd.Series(open_, index=index, dtype=float)
    return pd.DataFrame({"open": open_, "high": np.maximum(open_, close) * 1.01,
                         "low": np.minimum(open_, close) * 0.99, "close": close, "volume": 1000.0})


def test_clean_data_has_no_notes_and_is_unchanged():
    df = frame(100 * np.exp(np.cumsum(np.random.default_rng(1).normal(0, 0.01, 300))))
    cleaned, notes = clean_prices(df)
    assert notes == []
    pd.testing.assert_frame_equal(cleaned, df)


def test_unit_break_like_thyao_2005_is_rescaled():
    """THYAO.IS 2005-01-03: YTL geçişi ölçeklenmemiş, fiyat bir günde ×981 (al-tut %16,9 milyon çıkıyordu)."""
    df = frame([0.0050, 0.0051, 0.0052, 0.0051, 0.0050, 0.0051, 0.0050, 4.95, 5.0, 5.1], start="2004-12-23")
    cleaned, notes = clean_prices(df)
    ratio = cleaned["close"] / cleaned["close"].shift(1)
    assert ratio.max() < 1.1 and ratio.min() > 0.9  # birim kırılması gitti, gerçek -%1 kaldı
    assert cleaned["close"].iloc[0] == pytest.approx(5.0)
    assert cleaned["volume"].iloc[0] == pytest.approx(1.0)  # adet de aynı oranda (yeni birimde daha az pay)
    assert cleaned["close"].iloc[-1] == 5.1  # kırılmadan sonrası değişmez
    assert any("birim" in note and "2005-01-03" in note and "1000" in note for note in notes)


def test_a_real_crash_is_not_rescaled_but_reported():
    """ASELS/YKBNK 2000-06-02 −%98: 10'un kuvvetine yakın değil; değiştirilmez, notla bildirilir."""
    df = frame([100, 101, 102, 2.0, 2.1, 2.2], start="2000-05-29")
    cleaned, notes = clean_prices(df)
    assert cleaned["close"].iloc[3] == 2.0
    assert any("2000-06-01" in note and "tek günde" in note for note in notes)


def test_missing_open_uses_previous_close_and_keeps_high_low_consistent():
    """Eski BIST verisi (2000–2004): açılış 0."""
    df = frame([10, 11, 12, 13], open_=[0, 0, 11.5, 0])
    cleaned, notes = clean_prices(df)
    assert cleaned["open"].tolist() == [10, 10, 11.5, 12]  # ilk gün: aynı günün kapanışı
    assert (cleaned["low"] <= cleaned[["open", "close"]].min(axis=1)).all()
    assert (cleaned["high"] >= cleaned[["open", "close"]].max(axis=1)).all()
    assert any("3 günde açılış" in note for note in notes)


def test_flat_candles_and_long_gaps_are_reported():
    """FER %80 düz mum; PL=F 22 boşluk; GBPTRY=X 864 günlük boşluk."""
    flat = frame([5.0] * 40 + list(np.linspace(5, 6, 10)))
    flat[["open", "high", "low"]] = flat[["close"]].to_numpy().repeat(3, axis=1)
    notes = clean_prices(flat)[1]
    assert any("düz" in note and "%" in note for note in notes)

    gap = pd.concat([frame([10, 10.1, 10.2], start="2003-01-01"), frame([10.3, 10.4], start="2005-06-01")])
    notes = clean_prices(gap)[1]
    assert any("boşluğu" in note and "2003-01-03" in note and "2005-06-01" in note for note in notes)


def test_negative_prices_are_left_for_the_measurement_to_reject():
    """CL=F 20.04.2020: gerçek negatif fiyat. Temizlik onu değiştirmez (ölçüm reddeder, 1/3)."""
    df = frame([18.0, 10.0, -37.6, 10.0, 13.8], start="2020-04-16")
    cleaned, notes = clean_prices(df)
    assert cleaned["close"].iloc[2] == -37.6
