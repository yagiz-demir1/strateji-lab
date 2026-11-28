import pandas as pd
import pytest
from stratlab.ui.tv_chart import chart_payload, chart_html


def test_chart_payload_structure():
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


def test_chart_html_contents():
    payload = {
        "candles": [{"time": "2025-01-01", "open": 100, "high": 105, "low": 95, "close": 102}],
        "volume": [{"time": "2025-01-01", "value": 1000, "color": "#26a69a80"}],
        "overlays": {},
        "panels": {},
        "markers": []
    }
    html = chart_html(payload, height=560)
    assert "https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js" in html
    assert "axisPressedMouseMove" in html
    assert "subscribeCrosshairMove" in html
    assert "subscribeVisibleLogicalRangeChange" in html
