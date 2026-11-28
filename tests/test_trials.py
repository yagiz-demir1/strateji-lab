'''Arayuz denemelerinin kaydi ve gelistirme donemi testleri (G-039).'''

import json
import os
import pandas as pd
pytest = __import__('pytest')

from stratlab.results.db import log_trial, count_trials, _get_connection
from stratlab.ui.compare import add_deflated_sharpe
from stratlab.validation.dsr import deflated_sharpe


def test_trials_db_functions(tmp_path):
    '''log_trial and count_trials functions test.'''
    db_file = tmp_path / "test_trials.sqlite"
    db_path = str(db_file)

    assert count_trials(db_path, "gelistirme") == 0

    trial_data = {
        "ticker": "THYAO.IS",
        "strategy": "ma_crossover",
        "params": {"fast": 50, "slow": 200},
        "start": "2023-01-01",
        "end": "2024-01-01",
        "period": "gelistirme",
        "source": "arayuz",
    }

    log_id = log_trial(db_path, trial_data)
    assert isinstance(log_id, int)
    assert count_trials(db_path, "gelistirme") == 1
    assert count_trials(db_path, "final") == 0

    log_trial(db_path, trial_data)
    log_trial(db_path, {**trial_data, "period": "final"})

    assert count_trials(db_path, "gelistirme") == 2
    assert count_trials(db_path, "final") == 1


def test_add_deflated_sharpe_with_trials(tmp_path):
    '''add_deflated_sharpe function includes ui trial count in N.'''
    db_file = tmp_path / "test_dsr_trials.sqlite"
    db_path = str(db_file)

    # Log 2 ui trials for gelistirme
    log_trial(db_path, {"ticker": "THYAO.IS", "strategy": "ma_crossover", "period": "gelistirme", "source": "arayuz"})
    log_trial(db_path, {"ticker": "ASELS.IS", "strategy": "rsi_reversion", "period": "gelistirme", "source": "arayuz"})

    runs_df = pd.DataFrame([
        {
            "id": 1,
            "ticker": "THYAO.IS",
            "strategy": "ma_crossover",
            "period": "gelistirme",
            "error": None,
            "sr_daily": 0.05,
            "ret_skew": 0.1,
            "ret_kurt": 3.2,
            "ex_sr_daily": 0.02,
            "ex_ret_skew": 0.0,
            "ex_ret_kurt": 3.0,
            "n_days": 500,
        },
        {
            "id": 2,
            "ticker": "ASELS.IS",
            "strategy": "rsi_reversion",
            "period": "gelistirme",
            "error": None,
            "sr_daily": 0.04,
            "ret_skew": 0.2,
            "ret_kurt": 3.1,
            "ex_sr_daily": 0.01,
            "ex_ret_skew": 0.0,
            "ex_ret_kurt": 3.0,
            "n_days": 500,
        },
        {
            "id": 3,
            "ticker": "AAPL",
            "strategy": "momentum_12_1",
            "period": "gelistirme",
            "error": None,
            "sr_daily": 0.06,
            "ret_skew": -0.1,
            "ret_kurt": 3.5,
            "ex_sr_daily": 0.03,
            "ex_ret_skew": 0.0,
            "ex_ret_kurt": 3.0,
            "n_days": 500,
        },
    ])

    frame = pd.DataFrame([
        {
            "Grup": "bist",
            "Varlık": "THYAO.IS",
            "Strateji": "ma_crossover",
            "Dönem": "gelistirme",
            "Strateji getirisi": 0.15,
            "Al-tut getirisi": 0.10,
            "Getiri farkı": 0.05,
            "Sharpe": 0.8,
            "Al-tut Sharpe": 0.6,
            "Sharpe farkı": 0.2,
            "En büyük düşüş": -0.2,
            "İşlem": 45,
            "Yeterli işlem": True,
            "_sr_daily": 0.05,
            "_ret_skew": 0.1,
            "_ret_kurt": 3.2,
            "_ex_sr_daily": 0.02,
            "_ex_ret_skew": 0.0,
            "_ex_ret_kurt": 3.0,
            "_n_days": 500,
        }
    ])

    res = add_deflated_sharpe(frame, runs_df, db_path=db_path)
    assert "DSR" in res.columns
    assert not pd.isna(res.iloc[0]["DSR"])


def test_ui_trials_app_test(tmp_path, monkeypatch):
    '''AppTest ile arayuzde calistirma yapildiginda trials tablosuna kaydedildigini test eder.'''
    import numpy as np
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    import stratlab.ui.logic as logic

    db_path = str(tmp_path / "sonuclar.sqlite")

    def wave_source(ticker, start, end):
        dates = pd.bdate_range(start, periods=400)
        close = 100 + 10 * np.sin(np.arange(400) / 15.0) + np.arange(400) * 0.02
        return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000},
                            index=dates)

    real_run_selected = logic.run_selected
    monkeypatch.setattr(logic, "run_selected", lambda **kw: real_run_selected(
        **kw, source=wave_source, cache_dir=str(tmp_path / "cache")))
    app_path = Path(__file__).parent.parent / "src" / "stratlab" / "ui" / "app.py"

    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    
    # Veritabani yolunu ayarla
    at.sidebar.text_input[0].set_value(db_path).run()
    
    # Calistir butonuna bas
    at.sidebar.button[0].click().run()
    assert not at.exception and len(at.error) == 0

    # trials tablosunda 1 deneme olmali
    assert count_trials(db_path, "gelistirme") == 1
