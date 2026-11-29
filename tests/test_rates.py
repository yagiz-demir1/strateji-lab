"""Nakit getirisi ve faiz verisi yükleme testleri (G-051)."""

import pandas as pd
import pytest
from stratlab.data.rates import currency_of, load_rates, daily_cash_returns

def test_currency_of():
    """Varlık kodundan para birimi eşlemesini test eder."""
    assert currency_of("THYAO.IS") == "TRY"
    assert currency_of("GARAN.IS") == "TRY"
    assert currency_of("SAP.DE") == "EUR"
    assert currency_of("^GDAXI") == "EUR"
    assert currency_of("AAPL") == "USD"
    assert currency_of("GC=F") == "USD"

def test_load_rates_missing_file(tmp_path, monkeypatch):
    """Dosya yoksa boş seri döndüğünü test eder."""
    # Olmayan bir klasör
    empty_dir = tmp_path / "empty"
    rates = load_rates("TRY", rates_dir=empty_dir)
    assert isinstance(rates, pd.Series)
    assert rates.empty

def test_load_rates_csv(tmp_path):
    """CSV dosyasından faiz verisi yüklemeyi test eder."""
    csv_content = "date,annual_pct\n2025-01-01,36.0\n2025-01-10,40.0"
    (tmp_path / "TRY.csv").write_text(csv_content)
    
    rates = load_rates("TRY", rates_dir=tmp_path)
    assert len(rates) == 2
    assert rates.index[0] == pd.Timestamp("2025-01-01")
    assert rates.iloc[0] == 36.0
    assert rates.iloc[1] == 40.0
    assert rates.index.is_monotonic_increasing

def test_daily_cash_returns_logic():
    """Nakit getiri hesaplama mantığını ve takvim günü farkını test eder."""
    # 2025-01-03 Cuma, 2025-01-06 Pazartesi
    idx = pd.to_datetime(["2025-01-03", "2025-01-06"])
    # 2025-01-01'den itibaren %36 faiz
    rates = pd.Series([36.0], index=pd.to_datetime(["2025-01-01"]))
    
    returns = daily_cash_returns(idx, rates)
    
    # İlk gün her zaman 0
    assert returns.iloc[0] == 0.0
    # İkinci gün (Pazartesi): Cuma'dan beri 3 takvim günü geçmiş
    # Formül: (1 + 36/100) ^ (3 / 365) - 1
    expected = (1.36 ** (3 / 365)) - 1.0
    assert pytest.approx(returns.iloc[1], rel=1e-7) == expected

def test_daily_cash_returns_cumulative():
    """Sabit faizle 365 gün sonunda bileşik getiriyi test eder."""
    # 366 gün (365 aralık)
    idx = pd.date_range("2025-01-01", periods=366, freq="D")
    rates = pd.Series([36.0], index=pd.to_datetime(["2025-01-01"]))
    
    returns = daily_cash_returns(idx, rates)
    total_equity = (1.0 + returns).prod()
    
    # 365 takvim günü sonunda 1.36 olmalı
    assert pytest.approx(total_equity, abs=1e-6) == 1.36

def test_daily_cash_returns_empty_rates():
    """Faiz verisi yoksa getirilerin 0 olduğunu test eder."""
    idx = pd.date_range("2025-01-01", periods=5, freq="D")
    returns = daily_cash_returns(idx, pd.Series(dtype=float))
    assert (returns == 0).all()
