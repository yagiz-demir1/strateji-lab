"""Ayrılmış dönem (holdout) sabit başlangıç ve erişim kaydı testleri (G-045)."""

import pandas as pd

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
