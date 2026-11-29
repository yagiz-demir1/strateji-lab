"""Toplu çalıştırmaların deneme sayısına girmesi görevini (G-055) test eder."""

import sqlite3
import pandas as pd
import pytest
from stratlab.results.db import log_trial, count_trials, save_run
from stratlab.batch import run_batch
from stratlab.ui.compare import comparison_frame, add_deflated_sharpe

def test_count_trials_with_source(tmp_path):
    """count_trials fonksiyonunun kaynak bazlı filtreleme yapıp yapmadığını test eder."""
    db_path = str(tmp_path / "test_count.sqlite")
    
    # Farklı kaynaklardan denemeler ekle
    log_trial(db_path, {"period": "gelistirme", "source": "arayuz"})
    log_trial(db_path, {"period": "gelistirme", "source": "toplu"})
    log_trial(db_path, {"period": "gelistirme", "source": "toplu"})
    log_trial(db_path, {"period": "final", "source": "toplu"})

    # Filtresiz sayım (eski davranış)
    assert count_trials(db_path, "gelistirme") == 3
    
    # Kaynak bazlı sayım (Yeni davranış)
    assert count_trials(db_path, "gelistirme", source="toplu") == 2
    assert count_trials(db_path, "gelistirme", source="arayuz") == 1
    assert count_trials(db_path, "final", source="toplu") == 1

def test_run_batch_logs_trials(tmp_path, monkeypatch):
    """run_batch fonksiyonunun her başarılı çalıştırma için deneme kaydettiğini test eder."""
    db_path = str(tmp_path / "test_batch_logs.sqlite")
    
    # run_selected'ı taklit et
    def mock_run_selected(**kwargs):
        idx = pd.date_range("2020-01-01", periods=5)
        return {
            "strat_equity": pd.Series([1.0, 1.1, 1.05, 1.15, 1.2], index=idx),
            "bench_equity": pd.Series([1.0, 1.01, 1.02, 1.03, 1.04], index=idx),
            "metrics": {"Toplam Getiri": 0.2, "Sharpe Oranı": 1.5, "İşlem Sayısı": 5},
            "notes": ["test"]
        }
    
    monkeypatch.setattr("stratlab.batch.run_selected", mock_run_selected)
    
    # 2 varlık x 1 strateji = 2 başarılı çalıştırma
    run_batch(
        tickers=["AAPL", "MSFT"],
        strategies=["macd"],
        start="2020-01-01",
        end="2020-01-10",
        cost_bps=10.0,
        db_path=db_path,
        source="mock"
    )
    
    # Toplam 2 deneme kaydedilmiş olmalı (kaynak="toplu")
    assert count_trials(db_path, "gelistirme", source="toplu") == 2

def test_dsr_sensitivity_to_batch_trials(tmp_path):
    """Aynı sonuçlara sahip ama farklı toplu deneme sayısına sahip durumlarda DSR değişimini test eder."""
    db_path = str(tmp_path / "test_dsr_sens.sqlite")
    
    # 1. Senaryo: 2 farklı runs kaydı (varyans > 0), 1 toplu deneme
    run_dict1 = {
        "ticker": "AAPL", "strategy": "macd", "period": "gelistirme",
        "ex_sr_daily": 0.05, "ex_ret_skew": 0.0, "ex_ret_kurt": 3.0,
        "n_days": 100, "sharpe": 1.0, "bench_sharpe": 0.5, "total_return": 0.1,
        "bench_total_return": 0.05, "error": None
    }
    run_dict2 = run_dict1.copy()
    run_dict2["ticker"] = "MSFT"
    run_dict2["ex_sr_daily"] = 0.01

    save_run(db_path, run_dict1)
    save_run(db_path, run_dict2)
    log_trial(db_path, {"period": "gelistirme", "source": "toplu"})
    
    con = sqlite3.connect(db_path)
    runs = pd.read_sql_query("SELECT * FROM runs", con)
    frame = comparison_frame(runs, period="gelistirme")
    
    res1 = add_deflated_sharpe(frame.copy(), runs, db_path=db_path)
    dsr1 = res1.iloc[0]["DSR"]
    
    # 2. Senaryo: Aynı runs kaydı ama 20 toplu deneme (N artar)
    for _ in range(19):
        log_trial(db_path, {"period": "gelistirme", "source": "toplu"})
        
    res2 = add_deflated_sharpe(frame.copy(), runs, db_path=db_path)
    dsr2 = res2.iloc[0]["DSR"]
    
    # N (deneme sayısı) arttığı için DSR (anlamlılık olasılığı) düşmeli.
    assert dsr2 < dsr1

def test_backward_compatibility_and_mixed_sources(tmp_path):
    """Toplu denemesi olmayan eski DB'lerdeki davranışı ve farklı kaynakların birleşimini test eder."""
    db_path = str(tmp_path / "test_compat.sqlite")
    
    # runs tablosunda 2 farklı kombinasyon var (varyans > 0)
    run_data1 = {
        "ticker": "AAPL", "strategy": "macd", "period": "gelistirme",
        "ex_sr_daily": 0.05, "n_days": 100, "error": None
    }
    save_run(db_path, run_data1)
    run_data2 = run_data1.copy()
    run_data2["ticker"] = "MSFT"
    run_data2["ex_sr_daily"] = 0.01
    save_run(db_path, run_data2)
    
    con = sqlite3.connect(db_path)
    runs = pd.read_sql_query("SELECT * FROM runs", con)
    frame = comparison_frame(runs, period="gelistirme")

    # Hiç trials kaydı yoksa N = len(runs) = 2 olmalı
    res_empty = add_deflated_sharpe(frame.copy(), runs, db_path=db_path)
    dsr_empty = res_empty.iloc[0]["DSR"]

    # Sadece arayüz denemeleri ekle: N = 2 + 3 = 5
    log_trial(db_path, {"period": "gelistirme", "source": "arayuz"})
    log_trial(db_path, {"period": "gelistirme", "source": "arayuz"})
    log_trial(db_path, {"period": "gelistirme", "source": "arayuz"})
    
    res_ui = add_deflated_sharpe(frame.copy(), runs, db_path=db_path)
    dsr_ui = res_ui.iloc[0]["DSR"]
    assert dsr_ui < dsr_empty

    # Toplu deneme ekle: 1 tane eklersek max(2, 1) = 2, N hala 2 + 3 = 5 kalmalı (eskisiyle aynı)
    log_trial(db_path, {"period": "gelistirme", "source": "toplu"})
    res_batch1 = add_deflated_sharpe(frame.copy(), runs, db_path=db_path)
    assert res_batch1.iloc[0]["DSR"] == dsr_ui

    # Toplu deneme sayısını 10 yaparsak: max(2, 10) = 10, N = 10 + 3 = 13 olur. DSR düşer.
    for _ in range(9):
        log_trial(db_path, {"period": "gelistirme", "source": "toplu"})
    res_batch10 = add_deflated_sharpe(frame.copy(), runs, db_path=db_path)
    assert res_batch10.iloc[0]["DSR"] < dsr_ui
