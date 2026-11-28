"""TradingView tarzı fiyat grafiği testleri (G-043).

Grafik tarayıcıda JavaScript ile çizilir; burada saf fonksiyonların ürettiği veri ve HTML test edilir.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from stratlab.ui.charts import strategy_overlays, trade_markers
from stratlab.ui.tv_chart import LWC_URL, chart_html, chart_payload


def _prices(n=30):
    """Değerleri farklı sahte OHLCV verisi (iş günleri)."""
    dates = pd.bdate_range("2025-01-01", periods=n)
    close = 100 + 10 * np.sin(np.arange(n) / 4.0)
    return pd.DataFrame({"open": close - 0.5, "high": close + 1, "low": close - 1, "close": close,
                         "volume": 1000 + np.arange(n)}, index=dates)


def test_chart_payload_structure():
    """Mum verisi girdiyle aynı ve 30 satır."""
    dates = pd.date_range("2025-01-01", periods=30, freq="B")
    df = pd.DataFrame({
        "open": [100.0] * 30,
        "high": [105.0] * 30,
        "low": [95.0] * 30,
        "close": [102.0] * 30,
        "volume": [1000] * 30
    }, index=dates)

    payload = chart_payload(df)
    assert "candles" in payload
    assert "volume" in payload
    assert len(payload["candles"]) == 30
    assert payload["candles"][0] == {
        "time": "2025-01-01",
        "open": 100.0,
        "high": 105.0,
        "low": 95.0,
        "close": 102.0
    }
    # Düşüş gününde hacim rengi kırmızı olmalı (#ef535080)
    df.loc[dates[0], "open"] = 105.0
    df.loc[dates[0], "close"] = 100.0
    payload_down = chart_payload(df)
    assert payload_down["volume"][0]["color"] == "#ef535080"
    assert payload_down["volume"][1]["color"] == "#26a69a80"


def test_chart_html_contents():
    """HTML sürümlü kütüphane adresini ve eksen ölçekleme, imleç ve zaman ekseni bağlama ayarlarını içerir."""
    payload = {
        "candles": [{"time": "2025-01-01", "open": 100, "high": 105, "low": 95, "close": 102}],
        "volume": [{"time": "2025-01-01", "value": 1000, "color": "#26a69a80"}],
        "overlays": [],
        "panels": [],
        "markers": []
    }
    html = chart_html(payload, height=560)
    assert "https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js" in html
    assert "axisPressedMouseMove" in html
    assert "subscribeCrosshairMove" in html
    assert "subscribeVisibleLogicalRangeChange" in html


def test_overlays_drop_nan_days():
    """NaN içeren gösterge çizgisinde NaN günler yer almaz; her çizginin rengi farklı."""
    prices = _prices(30)
    sma = prices["close"].rolling(5).mean()
    payload = chart_payload(prices, overlays={"SMA 5": sma, "SMA 3": prices["close"].rolling(3).mean()})
    first = payload["overlays"][0]
    assert first["name"] == "SMA 5"
    assert len(first["data"]) == 26 and first["data"][0]["time"] == "2025-01-07"
    assert payload["overlays"][0]["color"] != payload["overlays"][1]["color"]


def test_markers_from_trade_markers_table():
    """G-037 trade_markers tablosu: al → altta yukarı ok 'AL', sat → üstte aşağı ok 'SAT'."""
    prices = _prices(6)
    markers = trade_markers(pd.Series([0, 1, 1, 0, 1, 1], index=prices.index))
    out = chart_payload(prices, markers=markers)["markers"]
    assert [m["text"] for m in out] == ["AL", "SAT", "AL"]
    assert out[0] == {"time": "2025-01-02", "position": "belowBar", "shape": "arrowUp", "color": "#26a69a", "text": "AL"}
    assert out[1]["position"] == "aboveBar" and out[1]["shape"] == "arrowDown"


def test_panels_from_strategy_overlays():
    """RSI paneli 30/70 seviyeleriyle, MACD paneli iki çizgi ve histogramla aktarılır; HTML'de panel başına bir grafik."""
    prices = _prices(80)
    _, rsi_panels = strategy_overlays("rsi_reversion", prices)
    rsi_payload = chart_payload(prices, panels=rsi_panels)
    panel = rsi_payload["panels"][0]
    assert panel["name"] == "RSI"
    assert sorted(lv["value"] for lv in panel["levels"]) == [30.0, 70.0]
    assert chart_html(rsi_payload).count("LightweightCharts.createChart(") == 2  # ana grafik + döngüdeki panel

    _, macd_panels = strategy_overlays("macd", prices)
    macd_panel = chart_payload(prices, panels=macd_panels)["panels"][0]
    assert [line["name"] for line in macd_panel["lines"]] == ["MACD", "Sinyal"]
    assert len(macd_panel["histogram"]) > 0


def test_html_embeds_payload_safely_and_legend_top_right():
    """Veri HTML'e JSON olarak gömülür; '</script>' metni sayfayı bozamaz; ayrıntı kutusu sağ üstte."""
    prices = _prices(10)
    payload = chart_payload(prices, overlays={"Ad</script>": prices["close"]})
    html = chart_html(payload)
    assert html.count("</script>") == 2  # sadece kütüphane etiketi ve sayfanın kendi betiği
    start = html.index("const payload = ") + len("const payload = ")
    embedded = json.loads(html[start:html.index(";\nconst PANEL_H")].replace("<\\/", "</"))
    assert embedded["candles"] == payload["candles"]
    assert "right: 70px" in html and "#legend" in html
    assert LWC_URL in html


def test_ui_tradingview_chart_runs(tmp_path, monkeypatch):
    """Arayüzde TradingView tarzı seçilip (RSI ile, panel dahil) çalıştırılınca hata yok."""
    from streamlit.testing.v1 import AppTest
    import stratlab.ui.logic as logic

    def wave_source(ticker, start, end):
        dates = pd.bdate_range(start, periods=900)
        close = 100 + 10 * np.sin(np.arange(900) / 15.0)
        return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000},
                            index=dates)

    real_run_selected = logic.run_selected
    monkeypatch.setattr(logic, "run_selected", lambda **kw: real_run_selected(
        **kw, source=wave_source, cache_dir=str(tmp_path / "cache")))
    app_path = Path(__file__).parent.parent / "src" / "stratlab" / "ui" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    at.sidebar.selectbox(key="chart_engine_select").set_value("TradingView tarzı").run()
    at.sidebar.selectbox(key="strategy_select").set_value("rsi_reversion").run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert len(at.error) == 0
    assert len(at.get("plotly_chart")) == 0  # Plotly yerine TradingView grafiği


def test_default_chart_is_tradingview_outside_tests(monkeypatch):
    """Ortam değişkeni yokken (gerçek kullanım) varsayılan grafik TradingView tarzıdır."""
    from streamlit.testing.v1 import AppTest

    monkeypatch.delenv("STRATLAB_GRAFIK", raising=False)
    app_path = Path(__file__).parent.parent / "src" / "stratlab" / "ui" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    assert at.sidebar.selectbox(key="chart_engine_select").value == "TradingView tarzı"
