'''Mum grafiği ve hacim görselleştirme testleri (G-036).'''

import pandas as pd
import pytest

from stratlab.ui.charts import price_chart


def test_price_chart_returns_figure_with_candlestick_and_bar():
    '''price_chart fonksiyonu Candlestick ve Bar izleri içeren Plotly Figure döndürmelidir.'''
    dates = pd.date_range('2025-01-01', periods=30)
    prices = pd.DataFrame({
        'open': [100.0] * 30,
        'high': [105.0] * 30,
        'low': [95.0] * 30,
        'close': [102.0] * 30,
        'volume': [1000] * 30,
    }, index=dates)

    fig = price_chart(prices)

    assert fig is not None
    # İki satırlı (subplot) bir grafik olmalı veya içinde Candlestick ve Bar barındırmalı
    traces = fig.data
    assert len(traces) >= 2

    candlestick_trace = None
    bar_trace = None
    for t in traces:
        if t.type == 'candlestick':
            candlestick_trace = t
        elif t.type == 'bar':
            bar_trace = t

    assert candlestick_trace is not None
    assert bar_trace is not None
    assert len(candlestick_trace.x) == 30
    assert len(bar_trace.y) == 30


def _ohlcv(n=30):
    """Değerleri birbirinden farklı sahte OHLCV verisi."""
    import numpy as np

    dates = pd.bdate_range("2025-01-01", periods=n)
    close = 100 + np.arange(n) * 0.5
    return pd.DataFrame(
        {"open": close - 0.3, "high": close + 1.0, "low": close - 1.0, "close": close, "volume": 1000 + np.arange(n)},
        index=dates,
    )


def test_price_chart_values_match_input():
    """Mum izinin açılış/en yüksek/en düşük/kapanış değerleri girdiyle aynı; tam 1 mum ve 1 hacim izi; iki satır."""
    prices = _ohlcv()
    fig = price_chart(prices)
    candles = [t for t in fig.data if t.type == "candlestick"]
    bars = [t for t in fig.data if t.type == "bar"]
    assert len(candles) == 1 and len(bars) == 1
    for col in ["open", "high", "low", "close"]:
        assert list(getattr(candles[0], col)) == list(prices[col])
    assert list(bars[0].y) == list(prices["volume"])
    assert fig.layout.xaxis.rangeslider.visible is False
    assert fig.layout.yaxis.title.text == "Fiyat"
    assert fig.layout.yaxis2.title.text == "Hacim"


def test_ui_shows_price_chart_after_run(tmp_path, monkeypatch):
    """Çalıştır'a basınca hata yok ve sayfada 1 Plotly grafiği var (sahte kaynak, ağa çıkmadan)."""
    import numpy as np
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    import stratlab.ui.logic as logic

    def wave_source(ticker, start, end):
        dates = pd.bdate_range(start, periods=300)
        close = 100 + 10 * np.sin(np.arange(300) / 8.0)
        return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000},
                            index=dates)

    real_run_selected = logic.run_selected

    def offline_run_selected(**kwargs):
        return real_run_selected(**kwargs, source=wave_source, cache_dir=str(tmp_path / "cache"))

    monkeypatch.setattr(logic, "run_selected", offline_run_selected)
    app_path = Path(__file__).parent.parent / "src" / "stratlab" / "ui" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert len(at.error) == 0
    assert len(at.get("plotly_chart")) == 1
