"""Portfolio motoru testleri (G-059)."""

import numpy as np
import pandas as pd
import pytest
from stratlab.engine.portfolio import align_closes, equal_weight, run_portfolio, strategy_weights


def test_align_closes_union_and_ffill():
    """Hizalama: ortak tarih ekseni, ffill ve geriye doldurmama kontrolü."""
    idx = pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-03"])
    df1 = pd.DataFrame({"close": [100.0, 101.0, 102.0]}, index=idx)
    df2 = pd.DataFrame({"close": [50.0, 52.0]}, index=idx[[0, 2]])  # 02.01 eksik (tatil)
    df3 = pd.DataFrame({"close": [10.0]}, index=idx[[2]])           # 03.01'de başlıyor

    aligned = align_closes({"A": df1, "B": df2, "C": df3})
    assert aligned.loc["2025-01-02", "B"] == 50.0  # ffill (önceki kapanış)
    assert aligned.loc["2025-01-03", "B"] == 52.0
    assert pd.isna(aligned.loc["2025-01-01", "C"])  # geriye doldurma yok
    assert aligned.loc["2025-01-03", "C"] == 10.0


def test_run_portfolio_basic_no_cost():
    """Temel portföy getirisi: iki varlık, maliyetsiz."""
    closes = pd.DataFrame(
        {"A": [100.0, 110.0], "B": [100.0, 90.0]},
        index=pd.to_datetime(["2025-01-01", "2025-01-02"]),
    )
    # A: %10 kâr, B: %10 zarar. 0.5 ağırlık ile toplam getiri 0 olmalı.
    weights = pd.DataFrame({"A": [0.5, 0.5], "B": [0.5, 0.5]}, index=closes.index)

    res = run_portfolio(closes, weights)
    np.testing.assert_allclose(res["equity"].to_numpy(), [1.0, 1.0])


def test_run_portfolio_invalid_weights():
    """Hata durumları: geçersiz ağırlıklar ve NaN fiyatlar."""
    closes = pd.DataFrame(
        {"A": [100.0, 101.0]},
        index=pd.to_datetime(["2025-01-01", "2025-01-02"]),
    )

    # Toplam mutlak ağırlık > 1
    w_bad = pd.DataFrame({"A": [1.1, 1.1]}, index=closes.index)
    with pytest.raises(ValueError, match="mutlak ağırlık 1'den büyük"):
        run_portfolio(closes, w_bad)

    # NaN ağırlık
    w_nan = pd.DataFrame({"A": [np.nan, 1.0]}, index=closes.index)
    with pytest.raises(ValueError):
        run_portfolio(closes, w_nan)

    # NaN fiyatlı varlığa ağırlık verilmesi
    closes_nan = pd.DataFrame({"A": [np.nan, 100.0]}, index=closes.index)
    w_ok = pd.DataFrame({"A": [0.5, 0.5]}, index=closes.index)
    with pytest.raises(ValueError, match="Fiyatı olmayan"):
        run_portfolio(closes_nan, w_ok)


def test_equal_weight_logic():
    """Eşit ağırlık: sadece fiyatı olan varlıklara dağılım."""
    closes = pd.DataFrame(
        {"A": [100.0, 101.0, 102.0], "B": [np.nan, 50.0, 51.0]},
        index=pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-03"]),
    )

    w = equal_weight(closes)
    # Gün 1: sadece A -> [1, 0]
    # Gün 2: A ve B -> [0.5, 0.5]
    np.testing.assert_allclose(w.iloc[0].to_numpy(), [1.0, 0.0])
    np.testing.assert_allclose(w.iloc[1].to_numpy(), [0.5, 0.5])


def test_strategy_weights_integration():
    """Kayıtlı strateji üzerinden ağırlık üretimi."""
    import stratlab.strategies  # Kayıt sistemini tetikler

    idx = pd.to_datetime(["2025-01-01", "2025-01-02"])
    # Sabit OHLCV tabloları
    df_a = pd.DataFrame(
        {"open": 100, "high": 100, "low": 100, "close": [100, 110], "volume": 1},
        index=idx,
    )
    df_b = pd.DataFrame(
        {"open": 100, "high": 100, "low": 100, "close": [100, 90], "volume": 1},
        index=idx,
    )

    # Varlık sayısı = 2. Ağırlıklar strateji pozisyonu / 2 olmalı.
    weights = strategy_weights(
        {"A": df_a, "B": df_b}, "ma_crossover", {"fast": 1, "slow": 2}
    )
    assert weights.shape == (2, 2)
    assert (weights <= 0.5).all().all()


def test_strategy_position_is_kept_on_the_assets_holiday():
    """Claude incelemesi: varlığın tatil gününde (diğer piyasa açık) pozisyon 0'a düşmemeli; düşerse pozisyondan çıkıp
    ertesi gün yeniden girilir (iki kez maliyet) ve ertesi günün getirisi kaçar."""
    from stratlab.strategies import registry
    from stratlab.strategies.registry import StrategyDef

    days = pd.bdate_range("2024-01-01", periods=4)
    a = pd.DataFrame({"close": [10.0, 11.0, 12.0, 13.0]}, index=days)
    b = pd.DataFrame({"close": [20.0, 21.0, 22.0]}, index=days.delete(2))  # b'nin 3. gün tatili
    name = "hep_uzun_g059_test"
    registry.register(StrategyDef(name=name, func=lambda prices, **_: pd.Series(1.0, index=prices.index)))
    try:
        weights = strategy_weights({"a": a, "b": b}, name)
    finally:
        registry._REGISTRY.pop(name, None)
    assert list(weights.index) == list(days)
    assert weights["b"].tolist() == [0.5, 0.5, 0.5, 0.5]
    closes = align_closes({"a": a, "b": b})
    result = run_portfolio(closes, weights, cost_bps=10)
    # Sadece 0. gündeki giriş maliyeti var (tatilde çıkış-giriş yok).
    assert result["equity"].iloc[0] == pytest.approx(1 - 0.001)
