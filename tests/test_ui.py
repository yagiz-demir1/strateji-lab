"""Tek varlık çalıştırma mantığı (`run_selected`) testleri (G-019)."""

import pandas as pd
from stratlab.ui.logic import run_selected


def test_run_selected_returns_expected_structure(tmp_path):
    """run_selected fonksiyonu strateji ve al-tut equity verilerini ve metrikleri döndürmelidir."""
    # Sahte veri
    dates = pd.date_range("2024-01-01", periods=30)
    fake_df = pd.DataFrame({
        "open": [100.0] * 30,
        "high": [101.0] * 30,
        "low": [99.0] * 30,
        "close": [100.0 + i for i in range(30)],
        "volume": [1000] * 30
    }, index=dates)
    
    source = lambda t, s, e: fake_df
    
    result = run_selected(
        ticker="THYAO.IS",
        strategy="ma_crossover",
        start="2024-01-01",
        end="2024-01-30",
        cost_bps=10.0,
        source=source,
        cache_dir=str(tmp_path / "cache"),
    )
    
    assert "strat_equity" in result
    assert "bench_equity" in result
    assert "metrics" in result
    assert isinstance(result["strat_equity"], pd.Series)
    assert isinstance(result["bench_equity"], pd.Series)
    assert isinstance(result["metrics"], dict)
    
    # Metriklerin varlığını kontrol et
    expected_metrics = [
        "Toplam Getiri", 
        "Al-tut Toplam Getiri", 
        "Yıllık Getiri", 
        "Yıllık Volatilite", 
        "Sharpe Oranı", 
        "En Büyük Düşüş", 
        "İşlem Sayısı", 
        "İsabet Oranı"
    ]
    for m in expected_metrics:
        assert m in result["metrics"]
