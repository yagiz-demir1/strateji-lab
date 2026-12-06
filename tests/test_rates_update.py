"""G-124 faiz kararları değişim noktaları ve birleştirme testleri.

Bu modül, faiz serilerinin değişim noktalarını belirleyen ve mevcut
dosyalara güvenle ekleyen fonksiyonları test eder.
"""

import numpy as np
import pandas as pd
import pytest
from stratlab.data import rates_update as ru

def test_change_points_logic():
    """Temel değişim noktası bulma, yuvarlama ve sıralama testi."""
    # Sırasız ve tekrarlı değerler içeren seri
    idx = pd.to_datetime(["2023-01-05", "2023-01-01", "2023-01-02", "2023-01-03", "2023-01-04"])
    # 4.00001 yuvarlanınca 4.0 olur, değişim sayılmaz; 5.0 geri dönüş değişimdir
    daily = pd.Series([5.0, 4.0, 4.0, 4.00001, 5.0], index=idx)

    # Kronolojik sıra:
    # 01-01: 4.0
    # 01-02: 4.0
    # 01-03: 4.00001 -> 4.0
    # 01-04: 5.0 (Değişim!)
    # 01-05: 5.0

    out = ru.change_points(daily)

    assert list(out.columns) == ["date", "annual_pct"]
    assert out["date"].tolist() == ["2023-01-01", "2023-01-04"]
    assert out["annual_pct"].tolist() == [4.0, 5.0]
    assert out.index.tolist() == [0, 1]

def test_change_points_handles_all_nan_or_empty():
    """NaN ve boş girdi durumlarının yönetimi."""
    # Hepsi NaN
    daily_nan = pd.Series([np.nan, np.nan], index=pd.to_datetime(["2023-01-01", "2023-01-02"]))
    out = ru.change_points(daily_nan)
    assert out.empty
    assert list(out.columns) == ["date", "annual_pct"]

    # Boş seri
    out_empty = ru.change_points(pd.Series(dtype=float, index=pd.DatetimeIndex([])))
    assert out_empty.empty
    assert list(out_empty.columns) == ["date", "annual_pct"]

def test_change_points_raises_error_on_duplicates():
    """Aynı tarihin birden fazla kez bulunması ValueError fırlatmalı."""
    idx = pd.to_datetime(["2023-01-01", "2023-01-01"])
    daily = pd.Series([1.0, 2.0], index=idx)
    with pytest.raises(ValueError, match="tarih"):
        ru.change_points(daily)

def test_midpoint_intersection():
    """Hedef aralığın orta noktası hesabı ortak günler üzerinden yapılır."""
    idx1 = pd.to_datetime(["2023-01-01", "2023-01-02", "2023-01-03"])
    idx2 = pd.to_datetime(["2023-01-02", "2023-01-03", "2023-01-04"])
    s1 = pd.Series([1.0, 2.0, 3.0], index=idx1)
    s2 = pd.Series([4.0, 5.0, 6.0], index=idx2)

    out = ru.midpoint(s1, s2)
    # Ortak günler: 02 ve 03
    # Jan 02: (2.0 + 4.0) / 2 = 3.0
    # Jan 03: (3.0 + 5.0) / 2 = 4.0
    assert out.index.tolist() == [pd.Timestamp("2023-01-02"), pd.Timestamp("2023-01-03")]
    assert out.tolist() == [3.0, 4.0]

def test_merge_rates_ignores_old_and_duplicates():
    """Mevcut veriye sadece sonrasındaki ve farklı olan değişimlerin eklenmesi."""
    existing = pd.DataFrame({"date": ["2023-01-01", "2023-01-10"], "annual_pct": [5.0, 5.5]})
    # 01-10 değeri aynı (eklenmemeli), 02-01 yeni değişim (eklenmeli), 02-02 aynı (eklenmemeli)
    update = pd.DataFrame({"date": ["2023-01-10", "2023-02-01", "2023-02-02"], "annual_pct": [5.5, 6.0, 6.0]})

    merged, notes = ru.merge_rates(existing, update)

    assert merged["date"].tolist() == ["2023-01-01", "2023-01-10", "2023-02-01"]
    assert merged["annual_pct"].tolist() == [5.0, 5.5, 6.0]
    assert notes == []

def test_merge_rates_conflict_detection():
    """Dosyadaki son değerle kaynaktaki değer çakışırsa not üretilmeli."""
    existing = pd.DataFrame({"date": ["2023-01-01"], "annual_pct": [5.0]})
    update = pd.DataFrame({"date": ["2023-01-01", "2023-02-01"], "annual_pct": [5.25, 6.0]})

    merged, notes = ru.merge_rates(existing, update)

    # Mevcut dosya verisi korunur
    assert merged.iloc[0]["annual_pct"] == 5.0
    assert len(notes) == 1
    assert "2023-01-01" in notes[0]
    assert "5.25" in notes[0]
    assert "5" in notes[0]

def test_merge_rates_empty_start():
    """Mevcut veri boşsa güncellemenin değişim noktaları alınır."""
    existing = pd.DataFrame(columns=["date", "annual_pct"])
    update = pd.DataFrame({"date": ["2023-01-01", "2023-01-02", "2023-02-01"], "annual_pct": [5.0, 5.0, 6.0]})

    merged, notes = ru.merge_rates(existing, update)

    assert merged["date"].tolist() == ["2023-01-01", "2023-02-01"]
    assert merged["annual_pct"].tolist() == [5.0, 6.0]
    assert notes == []
