"""Nakit getirisinin (faiz) sistem geneline entegrasyonu testleri (G-052)."""

import pandas as pd
import pytest
from stratlab.ui.logic import run_selected
from stratlab.batch import main as batch_main
from stratlab.experiments.runner import run_experiment

from stratlab.experiments.spec import validate_spec, spec_hash
from stratlab.results.db import load_runs

@pytest.fixture
def rates_setup(tmp_path, monkeypatch):
    """Test için geçici faiz dosyaları hazırlar."""
    rates_dir = tmp_path / "test_rates"
    rates_dir.mkdir()
    # TRY için yıllık %36.5 faiz (günlük approx %0.1 basit, %0.085 bileşik)
    (rates_dir / "TRY.csv").write_text("date,annual_pct\n2015-01-01,36.5")
    monkeypatch.setenv("STRATLAB_FAIZ_DIR", str(rates_dir))
    return rates_dir

def test_run_selected_cash_integration(rates_setup):
    """run_selected cash=True parametresini desteklemeli ve nakit getirisi eklemeli."""
    # Sabit fiyatlı 20 günlük veri
    dates = pd.date_range("2015-01-01", periods=20, freq="D")
    df = pd.DataFrame({
        "open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0, "volume": 1000
    }, index=dates)
    
    def source_fn(*args, **kwargs): return df

    # 1. Nakit kapalı: Getiri 0 olmalı
    res_off = run_selected("THYAO.IS", "ma_crossover", "2015-01-01", "2015-01-20", 0.0, 
                           source=source_fn, cash=False)
    assert res_off["metrics"]["Toplam Getiri"] == 0.0
    
    # 2. Nakit açık: Hep nakitte duran bir strateji (ma_crossover 50/200 20 günde hep 0 verir)
    res_on = run_selected("THYAO.IS", "ma_crossover", "2015-01-01", "2015-01-20", 0.0, 
                          source=source_fn, cash=True)
    
    assert res_on["cash_currency"] == "TRY"
    assert res_on["cash_rates_found"] is True
    # Getiri pozitif olmalı
    assert res_on["metrics"]["Toplam Getiri"] > 0.0
    assert res_on["strat_equity"].iloc[-1] > 1.0

def test_batch_cash_cli(rates_setup, tmp_path):
    """Batch CLI --nakitsiz bayrağını desteklemeli ve DB'ye cash=0 yazmalı."""
    db_path = tmp_path / "batch_test.sqlite"
    dates = pd.date_range("2015-01-01", periods=5, freq="D")
    df = pd.DataFrame({"open":100, "high":100, "low":100, "close":100, "volume":1000}, index=dates)
    
    batch_main([
        "--tickers", "THYAO.IS", "--strategies", "ma_crossover",
        "--start", "2015-01-01", "--end", "2015-01-06",
        "--db", str(db_path), "--nakitsiz"
    ], source=lambda *a, **k: df)
    
    runs = load_runs(str(db_path))
    assert "cash" in runs.columns
    assert int(runs.iloc[0]["cash"]) == 0

def test_experiment_spec_cash_default():
    """Deney tanımında 'cash' varsayılan olarak true olmalı."""
    spec = {"asset": "THYAO.IS", "strategy": {"name": "ma_crossover"}}
    validated = validate_spec(spec)
    assert "cash" in validated
    assert validated["cash"] is True
    
    # spec_hash cash değerine duyarlı olmalı
    h1 = spec_hash({"asset": "THYAO.IS", "strategy": {"name": "ma_crossover"}, "cash": True})
    h2 = spec_hash({"asset": "THYAO.IS", "strategy": {"name": "ma_crossover"}, "cash": False})
    assert h1 != h2

def test_run_experiment_passes_cash(rates_setup, tmp_path):
    """run_experiment tanımındaki cash ayarını run_selected'a geçirmeli."""
    db_path = tmp_path / "exp_test.sqlite"
    # Veri 2 yıldan uzun olmalı (varsayılan period=gelistirme için); 1500 gün yaklaşık 4 yıl.
    dates = pd.date_range("2015-01-01", periods=1500, freq="D")
    df = pd.DataFrame({"open":100, "high":100, "low":100, "close":100, "volume":1000}, index=dates)
    
    spec = {
        "asset": "THYAO.IS", 
        "strategy": {"name": "ma_crossover"},
        "cash": False
    }
    result = run_experiment(spec, str(db_path), source=lambda *a, **k: df)
    assert result["metrics"]["Toplam Getiri"] == 0.0
