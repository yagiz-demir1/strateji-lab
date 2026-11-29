"""Grafik sayfası ve gösterge katmanları testleri (G-066)."""

import os
import pandas as pd
from streamlit.testing.v1 import AppTest

from stratlab.ui.layers import indicator_layers
from stratlab.ui.tv_chart import chart_payload
from tests.helpers import load_fixture


def test_indicator_layers_basic():
    """indicator_layers fonksiyonunun fiyat ve panel katmanlarını ve etiketleri üretmesini doğrular."""
    prices = load_fixture("yukselen")
    selections = [
        {"name": "ema", "params": {"window": 20}, "display": "fiyat"},
        {"name": "rsi", "params": {"window": 14}, "display": "panel", "levels": [30, 70]},
    ]
    overlays, panels = indicator_layers(prices, selections)

    assert "EMA(20)" in overlays
    assert len(panels) == 1
    assert panels[0]["name"] == "RSI(14)"
    assert "series" in panels[0]
    assert len(panels[0]["lines"]) == 2
    assert panels[0]["lines"][0][1] == 30.0
    assert panels[0]["lines"][1][1] == 70.0


def test_indicator_layers_formula():
    """indicator_layers fonksiyonunun formül girdisini doğru hesaplamasını doğrular."""
    prices = load_fixture("yukselen")
    selections = [
        {"formula": "close / sma(close, 20)", "display": "panel", "label": "Oran"},
    ]
    overlays, panels = indicator_layers(prices, selections)

    assert len(overlays) == 0
    assert len(panels) == 1
    assert panels[0]["name"] == "Oran"
    assert isinstance(panels[0]["series"], pd.Series)


def test_chart_payload_log_scale():
    """chart_payload fonksiyonunun log_scale seçeneğini doğru aktarmasını doğrular."""
    prices = load_fixture("yukselen")
    payload_normal = chart_payload(prices, log_scale=False)
    payload_log = chart_payload(prices, log_scale=True)

    assert payload_normal["log_scale"] is False
    assert payload_log["log_scale"] is True


def test_chart_page_apptest(monkeypatch):
    """AppTest ile 2_Grafik.py sayfasının hata vermeden çalışmasını ve veriyi yüklemesini doğrular."""
    prices = load_fixture("yukselen")

    def mock_load_prices(ticker, start, end, **kwargs):
        return prices

    monkeypatch.setattr("stratlab.ui.pages.2_Grafik.load_prices", mock_load_prices)

    # AppTest path'i caller dosyaya göre relative çözdüğü için tests/ klasöründen dışarı çıkılmalı.
    path = os.path.join(os.path.dirname(__file__), "../src/stratlab/ui/pages/2_Grafik.py")
    at = AppTest.from_file(path, default_timeout=10)
    at.run()
    assert not at.exception

    # Göstergeler ve formül seçip tekrar çalıştır
    at.multiselect[0].select("ema")
    at.text_input[0].input("rsi(close, 14)")
    at.run()
    assert not at.exception
