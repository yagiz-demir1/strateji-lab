"""Strateji durumu modülü birim testleri (G-125)."""

import pandas as pd
import pytest
from stratlab.results.status import position_status, summarize

def test_position_status_basic_long():
    """Temel uzun pozisyon durumunu test eder."""
    idx = pd.to_datetime(["2023-01-01", "2023-01-02", "2023-01-03"])
    pos = pd.Series([0, 1, 1], index=idx)
    close = pd.Series([100.0, 110.0, 121.0], index=idx)
    
    res = position_status(pos, close)
    assert res["state"] == "uzun"
    assert res["since"] == "2023-01-02"
    assert res["bars"] == 2
    assert res["previous_state"] == "nakit"
    assert res["changed_today"] is False
    assert res["entry_price"] == 110.0
    assert res["change"] == pytest.approx(0.1)

def test_position_status_changed_today():
    """Bugün değişen pozisyonu test eder."""
    idx = pd.to_datetime(["2023-01-01", "2023-01-02"])
    pos = pd.Series([1, 0], index=idx)
    close = pd.Series([100.0, 105.0], index=idx)
    
    res = position_status(pos, close)
    assert res["state"] == "nakit"
    assert res["changed_today"] is True
    assert res["previous_state"] == "uzun"
    assert res["entry_price"] is None

def test_summarize_counts():
    """Özet fonksiyonunun sayıları doğru topladığını test eder."""
    rows = [
        {"symbol": "S1", "status": {"state": "uzun", "changed_today": True}},
        {"symbol": "S2", "status": {"state": "uzun", "changed_today": False}},
        {"symbol": "S3", "status": {"state": "kisa", "changed_today": False}},
        {"symbol": "S4", "status": {"state": "nakit", "changed_today": True}},
        {"symbol": "S5", "status": None, "error": "hata"},
    ]
    res = summarize(rows)
    assert res == {"uzun": 2, "kisa": 1, "nakit": 1, "changed_today": 2, "errors": 1}
