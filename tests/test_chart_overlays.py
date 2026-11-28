"""Grafik gösterge çizgileri ve al/sat işaretleri için testler (G-037)."""

import pandas as pd
import pytest
import plotly.graph_objects as go
from stratlab.ui.charts import trade_markers, strategy_overlays, price_chart


def test_trade_markers_generation():
    """trade_markers fonksiyonu pozisyon değişimlerine göre doğru al/sat işaretlerini üretmelidir."""
    # Pozisyonlar: [0, 1, 1, 0, 1, 1]
    # İndeksler/tarihler
    dates = pd.date_range("2025-01-01", periods=6)
    positions = pd.Series([0, 1, 1, 0, 1, 1], index=dates)
    
    markers = trade_markers(positions)
    
    assert isinstance(markers, pd.DataFrame)
    assert list(markers.columns) == ["date", "side"]
    # 1. gün sonu / 2. gün başı (index 1): 0 -> 1 ("al")
    # 4. gün (index 3): 1 -> 0 ("sat")
    # 5. gün (index 4): 0 -> 1 ("al")
    assert len(markers) == 3
    assert markers.iloc[0]["side"] == "al"
    assert markers.iloc[1]["side"] == "sat"
    assert markers.iloc[2]["side"] == "al"


def test_strategy_overlays_structure():
    """strategy_overlays her strateji için doğru üst ve alt panelleri döndürmelidir."""
    dates = pd.date_range("2025-01-01", periods=50)
    close = pd.Series([100.0 + i for i in range(50)], index=dates)
    high = close + 2
    low = close - 2
    prices = pd.DataFrame({"open": close, "high": high, "low": low, "close": close, "volume": [1000] * 50}, index=dates)
    
    # rsi_reversion -> altta RSI paneli
    overlays, panels = strategy_overlays("rsi_reversion", prices)
    assert isinstance(overlays, dict)
    assert isinstance(panels, list)
    assert len(panels) >= 1
    assert any("RSI" in p.get("name", "") for p in panels)
    
    # ma_crossover -> üstte SMA 50 ve SMA 200
    overlays, panels = strategy_overlays("ma_crossover", prices)
    assert "SMA 50" in overlays
    assert "SMA 200" in overlays
    
    # momentum_12_1 -> üstte ve altta ek gösterge yok
    overlays, panels = strategy_overlays("momentum_12_1", prices)
    assert len(overlays) == 0
    assert len(panels) == 0


def test_price_chart_with_overlays_and_markers():
    """price_chart göstergeler ve işaretlerle birlikte doğru Plotly Figure nesnesi üretmelidir."""
    dates = pd.date_range("2025-01-01", periods=30)
    close = pd.Series([100.0 + i for i in range(30)], index=dates)
    prices = pd.DataFrame({"open": close, "high": close+1, "low": close-1, "close": close, "volume": [500] * 30}, index=dates)
    
    # rsi_reversion grafiği 3 satırlı olmalı (Mum + Hacim + RSI)
    _, panels = strategy_overlays("rsi_reversion", prices)
    markers = trade_markers(pd.Series([0, 1, 0, 1] + [1]*26, index=dates))
    
    fig = price_chart(prices, overlays=None, panels=panels, markers=markers)
    assert isinstance(fig, go.Figure)
    
    # İşaretlerin eklenip eklenmediğini kontrol et (Scatter izleri)
    trace_names = [t.name for t in fig.data]
    assert "Al" in trace_names
    assert "Sat" in trace_names
