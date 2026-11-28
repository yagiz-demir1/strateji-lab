"""Arayüz denemelerinin kaydı ve geliştirme dönemi testleri (G-039)."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from stratlab.results.db import count_trials, log_trial
from stratlab.ui.compare import add_deflated_sharpe, comparison_frame
from stratlab.validation.dsr import expected_max_sharpe, probabilistic_sharpe

APP_PATH = Path(__file__).parent.parent / "src" / "stratlab" / "ui" / "app.py"


def test_trials_db_functions(tmp_path):
    """log_trial ve count_trials: dönem başına deneme sayısı; olmayan veritabanında 0."""
    db_path = str(tmp_path / "test_trials.sqlite")
    assert count_trials(db_path, "gelistirme") == 0

    trial_data = {
        "ticker": "THYAO.IS", "strategy": "ma_crossover", "params": {"fast": 50, "slow": 200},
        "start": "2023-01-01", "end": "2024-01-01", "period": "gelistirme", "source": "arayuz",
    }
    log_id = log_trial(db_path, trial_data)
    assert isinstance(log_id, int)
    assert count_trials(db_path, "gelistirme") == 1
    assert count_trials(db_path, "final") == 0

    log_trial(db_path, trial_data)
    log_trial(db_path, trial_data)
    log_trial(db_path, {**trial_data, "period": "final"})
    assert count_trials(db_path, "gelistirme") == 3
    assert count_trials(db_path, "final") == 1


def test_add_deflated_sharpe_counts_ui_trials(tmp_path):
    """3 toplu satır + 2 arayüz denemesi → N = 5; varyans sadece toplu satırlardan; db_path yoksa N = 3."""
    db_path = str(tmp_path / "dsr_trials.sqlite")
    log_trial(db_path, {"ticker": "THYAO.IS", "strategy": "ma_crossover", "period": "gelistirme"})
    log_trial(db_path, {"ticker": "ASELS.IS", "strategy": "rsi_reversion", "period": "gelistirme"})
    log_trial(db_path, {"ticker": "AAPL", "strategy": "macd", "period": "final"})  # başka dönem sayılmaz

    base = {"grp": "bist", "period": "gelistirme", "total_return": 0.1, "bench_total_return": 0.1,
            "sharpe": 0.5, "bench_sharpe": 0.5, "max_drawdown": -0.1, "trades": 40, "n_days": 500, "error": None,
            "sr_daily": 0.05, "ret_skew": 0.0, "ret_kurt": 3.0, "ex_ret_skew": 0.0, "ex_ret_kurt": 3.0}
    runs = pd.DataFrame([
        {**base, "id": 1, "ticker": "T1", "strategy": "s1", "ex_sr_daily": 0.04},
        {**base, "id": 2, "ticker": "T2", "strategy": "s2", "ex_sr_daily": 0.01},
        {**base, "id": 3, "ticker": "T3", "strategy": "s3", "ex_sr_daily": -0.02},
    ])
    var_ex = float(np.var([0.04, 0.01, -0.02], ddof=1))

    with_ui = add_deflated_sharpe(comparison_frame(runs), runs, db_path=db_path)
    t1 = with_ui[with_ui["Varlık"] == "T1"].iloc[0]
    assert t1["DSR"] == pytest.approx(probabilistic_sharpe(0.04, expected_max_sharpe(5, var_ex), 500, 0.0, 3.0),
                                      abs=1e-9)

    without_ui = add_deflated_sharpe(comparison_frame(runs), runs)
    t1_plain = without_ui[without_ui["Varlık"] == "T1"].iloc[0]
    assert t1_plain["DSR"] == pytest.approx(
        probabilistic_sharpe(0.04, expected_max_sharpe(3, var_ex), 500, 0.0, 3.0), abs=1e-9)
    assert t1["DSR"] < t1_plain["DSR"]  # daha çok deneme → daha yüksek eşik


def _long_wave_source(ticker, start, end):
    """Ağa çıkmayan sahte kaynak: ≈ 3,5 yıl (900 iş günü), geliştirme dönemi boş kalmaz."""
    dates = pd.bdate_range(start, periods=900)
    close = 100 + 10 * np.sin(np.arange(900) / 15.0) + np.arange(900) * 0.02
    return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000},
                        index=dates)


def _offline_app(tmp_path, monkeypatch, calls):
    """Arayüzü sahte kaynakla açar; run_selected çağrılarının argümanlarını calls listesine yazar."""
    from streamlit.testing.v1 import AppTest
    import stratlab.ui.logic as logic

    real_run_selected = logic.run_selected

    def offline_run_selected(**kwargs):
        calls.append(kwargs)
        return real_run_selected(**kwargs, source=_long_wave_source, cache_dir=str(tmp_path / "cache"))

    monkeypatch.setattr(logic, "run_selected", offline_run_selected)
    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    at.run()
    return at


def test_ui_logs_each_run_in_development_period(tmp_path, monkeypatch):
    """İki kez Çalıştır → trials tablosunda 2 satır; varsayılan dönem geliştirme ve n_days o dönemin gün sayısı."""
    from stratlab.ui.logic import run_selected
    from stratlab.validation.holdout import split_holdout

    db_path = str(tmp_path / "sonuclar.sqlite")
    calls = []
    at = _offline_app(tmp_path, monkeypatch, calls)
    at.sidebar.text_input(key="db_path_input").set_value(db_path).run()
    at.sidebar.button[0].click().run()
    at.sidebar.button[0].click().run()

    assert not at.exception and len(at.error) == 0
    assert count_trials(db_path, "gelistirme") == 2
    assert count_trials(db_path, "final") == 0
    assert all(c["period"] == "gelistirme" for c in calls)

    kwargs = {k: v for k, v in calls[0].items()}
    res = run_selected(**kwargs, source=_long_wave_source, cache_dir=str(tmp_path / "cache"))
    dev, _ = split_holdout(_long_wave_source("X", kwargs["start"], kwargs["end"]), years=2)
    assert len(res["strat_equity"]) == len(dev)


def test_ui_final_period_warns_and_logs_final(tmp_path, monkeypatch):
    """Final seçilince aşırı uyum uyarısı görünür ve deneme 'final' olarak kaydedilir."""
    db_path = str(tmp_path / "sonuclar.sqlite")
    calls = []
    at = _offline_app(tmp_path, monkeypatch, calls)
    at.sidebar.text_input(key="db_path_input").set_value(db_path).run()
    at.sidebar.selectbox(key="period_select").set_value("final").run()
    assert any("Final dönemi" in w.value for w in at.warning)
    at.sidebar.button[0].click().run()

    assert not at.exception and len(at.error) == 0
    assert count_trials(db_path, "final") == 1
    assert calls[-1]["period"] == "final"


def test_ui_default_db_is_not_the_repository_file(temporary_results_db, tmp_path, monkeypatch):
    """Testlerde arayüzün varsayılan veritabanı geçici dosyadır (conftest); depodaki results/ dosyasına yazılmaz."""
    calls = []
    at = _offline_app(tmp_path, monkeypatch, calls)
    assert at.sidebar.text_input(key="db_path_input").value == str(temporary_results_db)
    at.sidebar.button[0].click().run()
    assert count_trials(str(temporary_results_db), "gelistirme") == 1
