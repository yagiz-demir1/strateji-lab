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


def _long_prices():
    """AppTest için 1 yıllık sahte günlük veri (haftalığa çevrilince satır sayısı belirgin azalsın)."""
    import numpy as np

    index = pd.bdate_range("2023-01-02", periods=260, name="date")
    close = pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(66).normal(0, 0.01, len(index)))), index=index)
    return pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99, "close": close, "volume": 1000.0})


def _caption_count(at) -> int:
    return int(next(c.value for c in at.caption if c.value.endswith(" mum")).split()[0])


def test_chart_page_apptest(monkeypatch):
    """Sayfa sahte veriyle açılır; iki gösterge ve bir formülle hatasız grafik çizer; haftalıkta mum sayısı azalır.

    İnceleme (Claude, 29.11): önceki test sayfa modülünü yamıyordu; AppTest sayfayı yeniden çalıştırdığı için gerçek
    load_prices çağrılıyor, internet engeli hatası st.error ile yutuluyor ve test boşa geçiyordu.
    """
    prices = _long_prices()
    monkeypatch.setattr("stratlab.data.loader.load_prices", lambda ticker, start, end, **kwargs: prices)

    path = os.path.join(os.path.dirname(__file__), "../src/stratlab/ui/pages/2_Grafik.py")
    at = AppTest.from_file(path, default_timeout=30)
    at.run()
    assert not at.exception
    assert not at.error
    daily = _caption_count(at)
    assert daily == len(prices)

    at.multiselect(key="indicators_select").select("ema").select("macd")
    at.run()
    at.text_input(key="formula_input").input("rsi(close, 14)")
    at.run()
    assert not at.exception
    assert not at.error, [e.value for e in at.error]
    assert at.get("plotly_chart"), "grafik çizilmedi"

    at.selectbox(key="timeframe_select").set_value("1w")
    at.run()
    assert not at.error, [e.value for e in at.error]
    assert _caption_count(at) < daily / 4


def test_macd_label_and_levels_from_registry():
    prices = _long_prices()
    overlays, panels = indicator_layers(prices, [{"name": "macd"}, {"name": "rsi"}, {"name": "bollinger"}])
    macd_panel = next(p for p in panels if p["name"].startswith("MACD"))
    assert macd_panel["name"] == "MACD(12, 26, 9)"  # varsayılan parametreler etikette
    assert [t["name"] for t in macd_panel["traces"]] == ["MACD(12, 26, 9)", "MACD(12, 26, 9) signal"]
    assert "histogram" in macd_panel
    rsi_panel = next(p for p in panels if p["name"].startswith("RSI"))
    assert [line[1] for line in rsi_panel["lines"]] == [30.0, 70.0]  # seviyeler kayıttan
    assert set(overlays) == {"BOLLINGER(20, 2) mid", "BOLLINGER(20, 2) upper", "BOLLINGER(20, 2) lower"}


def test_unknown_indicator_or_bad_formula_raises():
    import pytest

    prices = _long_prices()
    with pytest.raises(ValueError):
        indicator_layers(prices, [{"name": "yok_boyle"}])
    with pytest.raises(ValueError):
        indicator_layers(prices, [{"formula": "close[0]"}])


def test_log_scale_only_on_price_axis():
    from stratlab.ui.tv_chart import chart_html

    html = chart_html(chart_payload(_long_prices(), log_scale=True))
    assert '"log_scale": true' in html
    assert 'chart.priceScale("right").applyOptions' in html
