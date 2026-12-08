"""Dış veri hizalama testleri (G-135)."""

import pytest
import pandas as pd
import numpy as np
from vela.data import external as ext

@pytest.fixture
def setup_dirs(tmp_path):
    """Sahte faiz ve makro klas&ouml;rlerini hazırlar."""
    r = tmp_path / "faiz"
    r.mkdir()
    m = tmp_path / "makro"
    m.mkdir()
    (r / "TRY.csv").write_text("date,annual_pct\n2024-03-01,45.0\n2024-03-15,50.0\n", encoding="utf-8")
    rows = [
        "period,value,published",
        "2023-01-01,100.0,2023-02-03",
        "2024-01-01,150.0,2024-02-03",
        "2024-02-01,155.0,2024-03-03",
    ]
    (m / "tufe_tr.csv").write_text("\n".join(rows), encoding="utf-8")
    return {"rates_dir": r, "macro_dir": m}

def test_available_list():
    """Katalogdaki b&uuml;t&uuml;n beklenen seriler mevcut mu?"""
    items = ext.available()
    names = [i["name"] for i in items]
    expected = [
        "faiz:TRY", "faiz:EUR", "faiz:USD",
        "enflasyon:tufe_tr", "enflasyon:cpi_us", "enflasyon:cpi_de", "enflasyon:cpi_uk",
        "reel:TRY", "reel:EUR", "reel:USD"
    ]
    for name in expected:
        assert name in names
    for item in items:
        assert "title" in item and item["unit"] == "%"

def test_on_bars_faiz(setup_dirs):
    """Faiz kararlarının bar tarihlerine hizalanması."""
    index = pd.to_datetime(["2024-03-14", "2024-03-15", "2024-03-16"])
    out = ext.on_bars("faiz:TRY", index, **setup_dirs)
    assert out.iloc[0] == 45.0
    assert out.iloc[1] == 50.0
    assert out.iloc[2] == 50.0

def test_on_bars_enflasyon(setup_dirs):
    """Enflasyon (YoY) verisinin yayın tarihine g&ouml;re hizalanması."""
    index = pd.to_datetime(["2024-02-02", "2024-02-03"])
    out = ext.on_bars("enflasyon:tufe_tr", index, **setup_dirs)
    assert np.isnan(out.iloc[0])
    assert out.iloc[1] == pytest.approx(50.0) # (150/100 - 1)*100

def test_on_bars_reel(setup_dirs):
    """Reel faiz hesabı (faiz ve enflasyonun birleşimi)."""
    # 2024-03-15 faiz 50.0, enflasyon 50.0 (en son 2024-02-03'te yayımlanan 2024-01-01 verisi bilinir)
    index = pd.to_datetime(["2024-03-15"])
    out = ext.on_bars("reel:TRY", index, **setup_dirs)
    # ((1+0.5)/(1+0.5) - 1) * 100 = 0.0
    assert out.iloc[0] == pytest.approx(0.0)

def test_errors(setup_dirs):
    """Hatalı parametreler."""
    index = pd.to_datetime(["2024-01-01"])
    with pytest.raises(ValueError, match="faiz:UNKNOWN"):
        ext.on_bars("faiz:UNKNOWN", index, **setup_dirs)
    with pytest.raises(ValueError, match="enflasyon:unknown"):
        ext.on_bars("enflasyon:unknown", index, **setup_dirs)

def test_empty_index(setup_dirs):
    """Boş indeks boş seri d&ouml;ner."""
    out = ext.on_bars("faiz:TRY", [], **setup_dirs)
    assert len(out) == 0
    assert out.dtype == np.float64
