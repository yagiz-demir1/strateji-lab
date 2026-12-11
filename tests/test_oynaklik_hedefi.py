"""Oynaklığa göre pozisyon büyüklüğü (G-333, engine/risk.py): boyut = hedef oynaklık / son N mumun oynaklığı."""

import numpy as np
import pandas as pd
import pytest

from vela.engine.risk import VOL_BAND, RiskRules, apply_vol_target, combine_sizes, vol_scale
from vela.indicators.extra import hist_vol
from vela.web.risk_settings import RiskSettings, sized_positions


def days(n):
    return pd.date_range("2020-01-01", periods=n, freq="B")


def walk(n, seed=1, sigma=0.02):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, sigma, n))), index=days(n))


def test_scale_is_target_over_realised_vol_capped_at_one():
    close = walk(300)
    realised = hist_vol(close, 20)  # yıllık, yüzde; sadece o güne kadarki getirilerden
    scale = vol_scale(close, target_pct=10, window=20)
    assert scale.iloc[:20].isna().all()  # ısınma: 20 getiri dolmadan boyut yok
    expected = np.minimum(1.0, 10 / realised)
    pd.testing.assert_series_equal(scale.iloc[20:], expected.iloc[20:], check_names=False)
    assert (scale.dropna() <= 1.0).all()
    # Hedef gerçekleşen oynaklıktan çok yüksekse hep tam pozisyon
    assert (vol_scale(close, target_pct=1000, window=20).dropna() == 1.0).all()


def test_scale_does_not_look_ahead():
    close = walk(200)
    later = close.copy()
    later.iloc[150:] *= np.linspace(1, 3, 50)  # gelecekteki fiyatlar değişti
    a = vol_scale(close, 10, 20)
    b = vol_scale(later, 10, 20)
    pd.testing.assert_series_equal(a.iloc[:150], b.iloc[:150])


def test_size_set_at_entry_and_updated_only_beyond_band():
    index = days(8)
    raw = pd.Series([0.0, 1, 1, 1, 1, 0, 1, 1], index=index)
    scale = pd.Series([0.5, 0.5, 0.55, 0.30, 0.35, 0.9, np.nan, 0.8], index=index)
    out, info = apply_vol_target(raw, scale)
    # Giriş 0,5; 0,55 bant içinde (fark < 0,10) → 0,5 kalır; 0,30 bandı aşar → 0,30; 0,35 bant içinde.
    # 5. gün çıkış; 6. gün oynaklık bilinmiyor → girilmez; 7. gün girilir (0,8).
    assert out.tolist() == pytest.approx([0.0, 0.5, 0.5, 0.30, 0.30, 0.0, 0.0, 0.8])
    assert info["rebalances"] == 1
    assert info["trades"] == 2
    assert VOL_BAND == pytest.approx(0.10)


def test_short_positions_keep_sign_and_partial_positions_scale():
    index = days(4)
    raw = pd.Series([0.0, -1, -0.5, 0.5], index=index)
    scale = pd.Series([0.4, 0.4, 0.4, 0.4], index=index)
    out, _ = apply_vol_target(raw, scale)
    assert out.tolist() == pytest.approx([0.0, -0.4, -0.2, 0.2])


def test_combined_with_risk_per_trade_the_smaller_size_wins():
    index = days(4)
    trade = pd.Series([0.0, 0.25, 0.25, 0.0], index=index)  # zarar kes / işlem başına risk sonrası
    vol = pd.Series([0.0, 0.5, 0.1, 0.5], index=index)  # oynaklık hedefi sonrası
    out = combine_sizes(trade, vol)
    assert out.tolist() == pytest.approx([0.0, 0.25, 0.1, 0.0])  # zarar kesle çıkış (0) korunur


def test_rules_validation_and_default_is_off():
    assert not RiskRules().active
    assert RiskRules(vol_target_pct=15).active
    assert not RiskRules(vol_target_pct=15).trade_rules  # zarar kes gerekmez
    for bad in (0, -5, 201):
        with pytest.raises(ValueError):
            RiskRules(vol_target_pct=bad)
    with pytest.raises(ValueError):
        RiskRules(vol_target_pct=10, vol_window=1)


def test_settings_apply_vol_target_and_report_average_size():
    close = walk(300, sigma=0.03)  # yıllık ~%48 oynaklık
    frame = pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99, "close": close})
    raw = pd.Series(1.0, index=close.index)
    out, info = sized_positions(frame, raw, RiskSettings(vol_target_pct=12))
    assert (out.iloc[:20] == 0).all()
    held = out.iloc[20:]
    assert (held > 0).all() and (held < 0.5).all()
    assert info["avg_size"] == pytest.approx(float(held.mean()))
    assert info["trades"] == 1
    # Boş ayar: pozisyonlar aynen
    same, _ = sized_positions(frame, raw, RiskSettings())
    pd.testing.assert_series_equal(same, raw)
