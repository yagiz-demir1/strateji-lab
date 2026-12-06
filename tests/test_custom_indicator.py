"""Kullanıcı göstergesi derleme ve hesaplama modülü testleri (G-132)."""

import numpy as np
import pandas as pd
import pytest
from stratlab.indicators.custom import compile_indicator, lookahead_dates

@pytest.fixture
def sample_prices():
    index = pd.date_range("2024-01-01", periods=100)
    return pd.DataFrame({
        "open": np.random.randn(100) + 100,
        "high": np.random.randn(100) + 102,
        "low": np.random.randn(100) + 98,
        "close": np.random.randn(100) + 100,
        "volume": np.random.rand(100) * 1000
    }, index=index)

def test_compilation_success():
    code = """@gosterge(ad="Test", parametreler={"n": 10}, panel="fiyat", seviyeler=[10, 20])
def my_ind(f, g, p):
    return f.close.rolling(p.n).mean()
"""
    ind = compile_indicator(code)
    assert ind.name == "Test"
    assert ind.params == {"n": 10}
    assert ind.panel == "fiyat"
    assert ind.levels == (10.0, 20.0)

def test_compilation_errors():
    # Sözdizimi hatası
    with pytest.raises(ValueError, match="Sözdizimi hatası"):
        compile_indicator("def test(")
    
    # Decorator eksik
    with pytest.raises(ValueError, match="@gosterge"):
        compile_indicator("def test(f, g, p): return f.close")

    # Birden fazla decorator
    with pytest.raises(ValueError, match="Birden fazla"):
        compile_indicator("""@gosterge(ad=\"A\")
def a(f,g,p): return f.close
@gosterge(ad=\"B\")
def b(f,g,p): return f.close""")

    # Geçersiz panel
    with pytest.raises(ValueError, match="panel"):
        compile_indicator("@gosterge(ad=\"A\", panel=\"yan\")\ndef a(f,g,p): return f.close")

    # Boş ad
    with pytest.raises(ValueError, match="ad"):
        compile_indicator("@gosterge(ad=\" \")\ndef a(f,g,p): return f.close")

    # Geçersiz parametre tipi
    with pytest.raises(ValueError, match="parametre"):
        compile_indicator("@gosterge(ad=\"A\", parametreler={\"n\": \"10\"})\ndef a(f,g,p): return f.close")

def test_compute_single_series(sample_prices):
    code = """@gosterge(ad=\"S\")\ndef s(f,g,p): return f.close > 100"""
    ind = compile_indicator(code)
    res = ind.compute(sample_prices)
    assert isinstance(res, pd.DataFrame)
    assert list(res.columns) == ["deger"]
    assert res["deger"].dtype == np.float64
    assert set(res["deger"].unique()).issubset({0.0, 1.0})

def test_compute_dict_outputs(sample_prices):
    code = """@gosterge(ad=\"M\")\ndef m(f,g,p): return {\"ust\": f.high, \"alt\": f.low}"""
    ind = compile_indicator(code)
    res = ind.compute(sample_prices)
    assert list(res.columns) == ["ust", "alt"]
    assert (res["ust"] == sample_prices["high"]).all()

def test_compute_errors(sample_prices):
    # Series veya dict değil
    ind = compile_indicator("@gosterge(ad=\"A\")\ndef a(f,g,p): return 10")
    with pytest.raises(ValueError, match="Series"):
        ind.compute(sample_prices)

    # İndeks/Uzunluk farklı
    ind = compile_indicator("@gosterge(ad=\"A\")\ndef a(f,g,p): return f.close.iloc[1:]")
    with pytest.raises(ValueError, match="fiyat verisi"):
        ind.compute(sample_prices)

    # Sayı değil
    ind = compile_indicator("@gosterge(ad=\"A\")\ndef a(f,g,p): return f.close.astype(str)")
    with pytest.raises(ValueError, match="sayı"):
        ind.compute(sample_prices)

    # Geçersiz çıktı adı
    ind = compile_indicator("@gosterge(ad=\"A\")\ndef a(f,g,p): return {\"Hatalı!\": f.close}")
    with pytest.raises(ValueError, match="Hatalı!"):
        ind.compute(sample_prices)

    # Çıktı sayısı
    ind = compile_indicator("@gosterge(ad=\"A\")\ndef a(f,g,p): return {}")
    with pytest.raises(ValueError, match="çıktı"):
        ind.compute(sample_prices)

    # Çalışırken hata
    ind = compile_indicator("@gosterge(ad=\"A\")\ndef a(f,g,p): return 1/0")
    with pytest.raises(ValueError, match="çalışırken"):
        ind.compute(sample_prices)

def test_param_specs():
    code = """@gosterge(ad=\"P\", parametreler={\"n\": 14, \"k\": 2.0})\ndef p(f,g,p): return f.close"""
    ind = compile_indicator(code)
    specs = ind.param_specs()
    assert specs["n"]["type"] == "int"
    assert specs["n"]["default"] == 14
    assert specs["k"]["type"] == "float"
    assert specs["k"]["default"] == 2.0
    assert specs["n"]["min"] < 14 < specs["n"]["max"]

def test_lookahead(sample_prices):
    # Geleceğe bakmayan
    ind_ok = compile_indicator("@gosterge(ad=\"OK\")\ndef a(f,g,p): return f.close.shift(1)")
    assert lookahead_dates(ind_ok, sample_prices) == []

    # Geleceğe bakan
    ind_bad = compile_indicator("@gosterge(ad=\"BAD\")\ndef a(f,g,p): return f.close.shift(-1)")
    assert len(lookahead_dates(ind_bad, sample_prices)) > 0
