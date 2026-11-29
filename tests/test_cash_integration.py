"""Nakit getirisinin (faiz) sistem geneline entegrasyonu testleri (G-052)."""

import numpy as np
import pandas as pd
import pytest

from stratlab.batch import main as batch_main
from stratlab.batch import run_batch
from stratlab.engine.backtest import run_backtest
from stratlab.experiments.runner import run_experiment
from stratlab.experiments.spec import spec_hash, validate_spec
from stratlab.metrics import sharpe
from stratlab.results.db import load_runs
from stratlab.ui.logic import run_selected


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


# --- İnceleme ekleri (Claude, G-052) ---


def _random_source(n=900, seed=5):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2015-01-01", periods=n)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.015, n)))
    df = pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99, "close": close,
                       "volume": 1000.0}, index=idx)
    return lambda *args, **kwargs: df


def test_cash_off_is_bit_identical_to_plain_backtest(rates_setup):
    """cash=False: sonuçlar nakit getirisi hiç yokmuş gibi (eski hesap) bit bit aynı."""
    source = _random_source()
    res = run_selected("THYAO.IS", "macd", "2015-01-01", "2018-06-01", 10.0, source=source, cash=False)
    plain = run_backtest(res["prices"]["close"], res["positions"], cost_bps=10.0)
    pd.testing.assert_series_equal(res["strat_equity"], plain["equity"], check_exact=True, check_names=False)
    assert res["metrics"]["Sharpe Oranı"] == sharpe(plain["equity"])
    assert res["cash_returns"] is None


def test_cash_currency_usd_and_missing_file(rates_setup):
    """AAPL → USD; geçici klasörde USD.csv yok → nakit getirisi 0, sonuç nakitsizle aynı."""
    source = _random_source()
    on = run_selected("AAPL", "macd", "2015-01-01", "2018-06-01", 10.0, source=source, cash=True)
    off = run_selected("AAPL", "macd", "2015-01-01", "2018-06-01", 10.0, source=source, cash=False)
    assert on["cash_currency"] == "USD"
    assert on["cash_rates_found"] is False
    pd.testing.assert_series_equal(on["strat_equity"], off["strat_equity"], check_exact=True)


def test_comparison_table_sharpe_matches_metrics(rates_setup):
    """Arayüzdeki karşılaştırma tablosunun Sharpe'ı metriklerdeki nakitli Sharpe ile aynı."""
    res = run_selected("THYAO.IS", "rsi_reversion", "2015-01-01", "2018-06-01", 10.0,
                       source=_random_source(), cash=True)
    table = res["comparison"]
    assert table.loc["Sharpe Oranı", "Strateji"] == res["metrics"]["Sharpe Oranı"]
    assert table.loc["Sharpe Oranı", "Al-tut"] == res["metrics"]["Al-tut Sharpe Oranı"]


def test_batch_absolute_sharpe_of_all_cash_strategy_is_not_inflated(rates_setup, tmp_path):
    """Hep nakitte duran strateji: toplam getiri faiz kadar, ama mutlak Sharpe (sr_daily) 0.

    Sürekli düşen fiyatta ma_crossover (50/200) hiç alım yapmaz.
    """
    idx = pd.bdate_range("2015-01-01", periods=900)
    close = 100 * 0.999 ** np.arange(900)
    df = pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1000.0}, index=idx)
    frame = run_batch("THYAO.IS", "ma_crossover", "2015-01-01", "2018-06-01", 10.0,
                      db_path=str(tmp_path / "db.sqlite"), source=lambda *a, **k: df, cash=True)
    row = frame.iloc[0]
    assert row["error"] is None, row["error"]
    assert row["trades"] == 0
    assert row["total_return"] > 0.5  # %36,5 faizle ~3,4 yıl
    assert row["sr_daily"] == 0.0
