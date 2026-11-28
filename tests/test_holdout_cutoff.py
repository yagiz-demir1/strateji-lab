"""Ayrılmış dönem (holdout) sabit başlangıç ve erişim kaydı testleri (G-045)."""

import os
import pandas as pd
import pytest
from unittest.mock import patch

from stratlab.validation.holdout import split_holdout

def test_split_holdout_with_cutoff():
    """cutoff verildiğinde final döneminin o tarihten başlamasını kontrol eder."""
    # 2020-2026 iş günü verisi
    dates = pd.date_range("2020-01-01", "2026-12-31", freq="B")
    df = pd.DataFrame({"close": range(len(dates))}, index=dates)
    
    cutoff = "2024-11-29"
    # Mevcut kodda cutoff parametresi olmadığı için bu satır TypeError fırlatacaktır.
    dev, final = split_holdout(df, cutoff=cutoff)
    
    # Bitme şartı: final 2024-11-29 ile başlar
    assert final.index.min() == pd.Timestamp(cutoff)
    # Bitme şartı: geliştirme 2024-11-28'de biter (28'i Perşembe, 29'u Cuma)
    assert dev.index.max() == pd.Timestamp("2024-11-28")
    # Toplam veri bozulmamalı
    assert len(dev) + len(final) == len(df)

def test_holdout_start_env_priority(monkeypatch):
    """holdout_start() fonksiyonunun ortam değişkeni ve config önceliğini kontrol eder."""
    # validation.holdout içinde holdout_start fonksiyonunun tanımlanmasını bekliyoruz.
    # Henüz tanımlanmadığı için ImportError verecektir.
    from stratlab.validation.holdout import holdout_start
    
    # 1. STRATLAB_HOLDOUT_START set edilmişse onu döner
    monkeypatch.setenv("STRATLAB_HOLDOUT_START", "2023-01-01")
    assert holdout_start() == "2023-01-01"
    
    # 2. STRATLAB_HOLDOUT_START "" (boş) ise None döner (kayan pencere)
    monkeypatch.setenv("STRATLAB_HOLDOUT_START", "")
    assert holdout_start() is None
    
    # 3. Ortam değişkeni yoksa config.HOLDOUT_START döner
    monkeypatch.delenv("STRATLAB_HOLDOUT_START", raising=False)
    from stratlab.config import HOLDOUT_START
    assert holdout_start() == HOLDOUT_START

def test_count_trials_final():
    """Final dönemi denemelerinin doğru sayıldığını kontrol eder."""
    from stratlab.results.db import log_trial, count_trials
    import os
    
    db = os.environ.get("STRATLAB_DB")
    
    # Önceki denemelerden temiz olduğundan emin olalım (tmp_path sayesinde zaten temiz)
    start_count = count_trials(db, "final")
    
    log_trial(db, {"period": "final", "source": "arayuz"})
    log_trial(db, {"period": "gelistirme", "source": "arayuz"})
    log_trial(db, {"period": "final", "source": "arayuz"})
    
    assert count_trials(db, "final") == start_count + 2


def test_split_holdout_without_cutoff_keeps_rolling_behaviour(monkeypatch):
    """cutoff verilmezse split_holdout ortam değişkeni ya da config'den bağımsız olarak kayan 2 yıl kullanır."""
    monkeypatch.delenv("STRATLAB_HOLDOUT_START", raising=False)
    dates = pd.bdate_range("2015-01-01", "2024-12-31")
    _, final = split_holdout(pd.DataFrame({"close": range(len(dates))}, index=dates), years=2)
    assert final.index[0] == pd.Timestamp("2023-01-02")


def test_ui_final_uses_configured_cutoff_and_shows_count(tmp_path, monkeypatch):
    """Final seçilip çalıştırılınca run_selected'e ortamdaki sınır gider ve sayfada '1 kez' yazar."""
    import numpy as np
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    import stratlab.ui.logic as logic

    monkeypatch.setenv("STRATLAB_HOLDOUT_START", "2016-06-01")

    def source(ticker, start, end):
        dates = pd.bdate_range(start, periods=900)
        close = 100 + 10 * np.sin(np.arange(900) / 15.0)
        return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000},
                            index=dates)

    calls = []
    real_run_selected = logic.run_selected

    def offline_run_selected(**kwargs):
        calls.append(kwargs)
        return real_run_selected(**kwargs, source=source, cache_dir=str(tmp_path / "cache"))

    monkeypatch.setattr(logic, "run_selected", offline_run_selected)
    app_path = Path(__file__).parent.parent / "src" / "stratlab" / "ui" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    at.sidebar.selectbox(key="period_select").set_value("final").run()
    at.sidebar.button[0].click().run()

    assert not at.exception and len(at.error) == 0
    assert calls[-1]["cutoff"] == "2016-06-01"
    assert any("1 kez" in info.value for info in at.info)
