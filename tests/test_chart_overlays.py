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


def test_trade_markers_dates():
    """Görevdeki örnek: [0, 1, 1, 0, 1, 1] → 1. günde al, 3. günde sat, 4. günde al (tarihleriyle)."""
    dates = pd.date_range("2025-01-01", periods=6)
    markers = trade_markers(pd.Series([0, 1, 1, 0, 1, 1], index=dates))
    assert list(markers["date"]) == [dates[1], dates[3], dates[4]]
    assert list(markers["side"]) == ["al", "sat", "al"]


def _prices(n=260):
    """Dalgalı sahte OHLCV verisi (200 günlük ortalama için yeterli uzunlukta)."""
    import numpy as np

    dates = pd.bdate_range("2024-01-01", periods=n)
    close = pd.Series(100 + 10 * np.sin(np.arange(n) / 8.0), index=dates)
    return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000},
                        index=dates)


def test_rsi_chart_has_three_rows_and_rsi_trace():
    """rsi_reversion için şekil 3 satırlıdır (mum + hacim + RSI) ve RSI izi vardır."""
    prices = _prices()
    overlays, panels = strategy_overlays("rsi_reversion", prices)
    fig = price_chart(prices, overlays=overlays, panels=panels)
    y_axes = [k for k in fig.layout.to_plotly_json() if k.startswith("yaxis")]
    assert len(y_axes) == 3
    assert any(t.name == "RSI" for t in fig.data)


def test_ma_chart_has_two_extra_lines_and_marker_count():
    """ma_crossover için mum izine ek 2 çizgi var; 3 işaretli pozisyonda işaret noktalarının toplamı 3."""
    prices = _prices()
    overlays, panels = strategy_overlays("ma_crossover", prices)
    assert list(overlays) == ["SMA 50", "SMA 200"]
    positions = pd.Series(0, index=prices.index)
    positions.iloc[10:20] = 1
    positions.iloc[30:] = 1
    markers = trade_markers(positions)
    fig = price_chart(prices, overlays=overlays, panels=panels, markers=markers)
    lines = [t for t in fig.data if t.type == "scatter" and t.mode == "lines"]
    assert len(lines) == 2
    marker_traces = [t for t in fig.data if t.type == "scatter" and t.mode == "markers"]
    assert sum(len(t.x) for t in marker_traces) == 3
    symbols = {t.name: t.marker.symbol for t in marker_traces}
    assert symbols == {"Al": "triangle-up", "Sat": "triangle-down"}


def test_overlay_names_follow_params():
    """Parametre verilince çizgi adları parametreyi gösterir (G-038'de arayüzden değişecek)."""
    overlays, _ = strategy_overlays("ma_crossover", _prices(), params={"fast": 10, "slow": 30})
    assert list(overlays) == ["SMA 10", "SMA 30"]


def test_ui_macd_chart_runs(tmp_path, monkeypatch):
    """macd seçilip çalıştırılınca arayüzde hata yok ve 1 Plotly grafiği var (sahte kaynak)."""
    import numpy as np
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    import stratlab.ui.logic as logic

    def wave_source(ticker, start, end):
        dates = pd.bdate_range(start, periods=800)
        close = 100 + 10 * np.sin(np.arange(800) / 8.0)
        return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000},
                            index=dates)

    real_run_selected = logic.run_selected
    monkeypatch.setattr(logic, "run_selected", lambda **kw: real_run_selected(
        **kw, source=wave_source, cache_dir=str(tmp_path / "cache")))
    app_path = Path(__file__).parent.parent / "src" / "stratlab" / "ui" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    at.sidebar.selectbox(key="strategy_select").set_value("macd").run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert len(at.error) == 0
    assert len(at.get("plotly_chart")) == 1
