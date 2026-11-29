"""Açığa satış ödünç maliyeti ve işlem seçenekleri testleri (G-057)."""

import numpy as np
import pandas as pd
import pytest

from stratlab.engine.backtest import run_backtest
from stratlab.batch import main as batch_main
from stratlab.results.db import load_runs

DATES = pd.bdate_range("2023-01-02", "2024-01-02")

def flat(dates=DATES):
    return pd.Series(100.0, index=dates)

def test_borrow_bps_charged_on_short_position():
    # 365 takvim günü, yıllık 1000 bps (%10) ödünç maliyeti.
    # Hep -1 pozisyonda beklenen sermaye ≈ 0.9 (bileşik etkiden biraz farklı)
    close = flat()
    positions = pd.Series(-1.0, index=DATES)
    result = run_backtest(close, positions, borrow_bps=1000.0)
    
    assert result["equity"].iloc[-1] < 1.0
    assert result["equity"].iloc[-1] == pytest.approx(0.9, abs=0.005)

def test_long_positions_not_charged_borrow():
    close = flat()
    positions = pd.Series(1.0, index=DATES)
    # borrow_bps=1000 verilse de uzun pozisyon (p > 0) etkilenmemeli
    result = run_backtest(close, positions, borrow_bps=1000.0)
    assert result["equity"].iloc[-1] == 1.0

def test_zero_borrow_is_bit_identical():
    close = pd.Series([100.0, 105.0, 103.0], index=pd.to_datetime(["2023-01-01", "2023-01-02", "2023-01-03"]))
    positions = pd.Series([-1.0, -1.0, -1.0], index=close.index)
    
    res1 = run_backtest(close, positions, borrow_bps=0.0)
    res2 = run_backtest(close, positions)
    
    pd.testing.assert_frame_equal(res1, res2, check_exact=True)

def test_negative_borrow_bps_raises_value_error():
    with pytest.raises(ValueError):
        run_backtest(flat(), pd.Series(-1.0, index=DATES), borrow_bps=-5.0)

def test_batch_cli_saves_execution_and_borrow_bps(tmp_path, monkeypatch):
    db_path = tmp_path / "test.sqlite"
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    
    # Sahte veri kaynağı
    def fake_fetch(*args, **kwargs):
        df = pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "volume": 1000},
                          index=pd.bdate_range("2023-01-01", periods=10))
        return df
    
    monkeypatch.setattr("stratlab.data.loader._fetch_yfinance", fake_fetch)
    
    # CLI ile acilis ve 50 bps odunc maliyetiyle calistir
    argv = [
        "--tickers", "AAPL",
        "--strategies", "macd",
        "--start", "2023-01-01",
        "--end", "2023-01-10",
        "--islem", "acilis",
        "--odunc-bps", "50",
        "--db", str(db_path),
        "--cache-dir", str(cache_dir)
    ]
    
    batch_main(argv)
    
    runs = load_runs(str(db_path))
    assert len(runs) == 1
    assert runs.iloc[0]["execution"] == "next_open"
    assert float(runs.iloc[0]["borrow_bps"]) == 50.0
