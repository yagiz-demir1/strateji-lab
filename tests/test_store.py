"""Parquet + DuckDB veri deposu testleri (G-063)."""

import os
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

# Modül henüz yazılmadığı için importlar test fonksiyonları içinde yapılacak.

@pytest.fixture
def temp_store(tmp_path):
    """Geçici bir depo klasörü sağlar."""
    return tmp_path / "depo"

@pytest.fixture
def sample_df():
    """10 günlük örnek yükselen veri."""
    dates = pd.date_range("2023-01-01", periods=10, freq="D")
    df = pd.DataFrame({
        "open": np.linspace(100, 110, 10),
        "high": np.linspace(105, 115, 10),
        "low": np.linspace(95, 105, 10),
        "close": np.linspace(102, 112, 10),
        "volume": np.array([1000] * 10, dtype=float)
    }, index=dates)
    df.index.name = "date"
    return df

def test_write_read_parity(temp_store, sample_df):
    """Yazılan verinin bit bit aynı okunduğunu doğrular (özel karakterli semboller dahil)."""
    from stratlab.data.store import write_prices, read_prices
    
    # urllib.parse.quote test edilecek semboller
    tickers = ["AAPL", "^GDAXI", "GC=F"]
    for ticker in tickers:
        write_prices(ticker, sample_df, root=temp_store)
        read_df = read_prices(ticker, root=temp_store)
        
        # Sembol sütunu otomatik eklenmiş olmalı, karşılaştırma için onu siliyoruz ya da sample_df'e ekliyoruz
        expected = sample_df.copy()
        expected["symbol"] = ticker
        pd.testing.assert_frame_equal(expected, read_df)

def test_read_filtering(temp_store, sample_df):
    """[start, end) süzgecinin doğruluğunu kontrol eder."""
    from stratlab.data.store import write_prices, read_prices
    
    write_prices("AAPL", sample_df, root=temp_store)
    
    # 2023-01-03 dahil, 2023-01-06 hariç -> 3, 4, 5. günler (3 satır)
    filtered = read_prices("AAPL", start="2023-01-03", end="2023-01-06", root=temp_store)
    assert len(filtered) == 3
    assert filtered.index[0] == pd.Timestamp("2023-01-03")
    assert filtered.index[-1] == pd.Timestamp("2023-01-05")

def test_resample_prices_weekly():
    """Haftalık mum hesaplamasını ve tarih kuralını doğrular."""
    from stratlab.data.store import resample_prices
    
    # 2023-01-02 Pazartesi ... 2023-01-06 Cuma
    # 2023-01-09 Pazartesi ... 2023-01-10 Salı (ayrık hafta)
    dates = pd.to_datetime([
        "2023-01-02", "2023-01-03", "2023-01-04", "2023-01-05", "2023-01-06",
        "2023-01-09", "2023-01-10"
    ])
    df = pd.DataFrame({
        "open": [10, 11, 12, 13, 14, 20, 21],
        "high": [15, 16, 17, 18, 19, 25, 26],
        "low": [5, 6, 7, 8, 9, 15, 16],
        "close": [12, 13, 14, 15, 16, 22, 23],
        "volume": [100.0] * 7
    }, index=dates)
    df.index.name = "date"
    
    weekly = resample_prices(df, "1w")
    
    assert len(weekly) == 2
    # Tarih o dönemin verisi olan son günüdür (takvim sonu değil)
    assert weekly.index[0] == pd.Timestamp("2023-01-06")
    assert weekly.iloc[0]["open"] == 10
    assert weekly.iloc[0]["high"] == 19
    assert weekly.iloc[0]["low"] == 5
    assert weekly.iloc[0]["close"] == 16
    assert weekly.iloc[0]["volume"] == 500.0
    
    # İkinci hafta Salı günü bitiyor (verideki son gün)
    assert weekly.index[1] == pd.Timestamp("2023-01-10")

def test_resample_prices_monthly():
    """Aylık mum hesaplamasını doğrular."""
    from stratlab.data.store import resample_prices
    
    dates = pd.to_datetime(["2023-01-30", "2023-01-31", "2023-02-01"])
    df = pd.DataFrame({
        "open": [10, 11, 20],
        "high": [15, 16, 25],
        "low": [5, 6, 15],
        "close": [12, 13, 22],
        "volume": [100.0, 100.0, 100.0]
    }, index=dates)
    df.index.name = "date"
    
    monthly = resample_prices(df, "1mo")
    assert len(monthly) == 2
    assert monthly.index[0] == pd.Timestamp("2023-01-31")
    assert monthly.index[1] == pd.Timestamp("2023-02-01")

def test_update_store(temp_store, sample_df):
    """update_store fonksiyonunun 3 zaman diliminde dosya oluşturduğunu doğrular."""
    from stratlab.data.store import update_store
    
    with patch("stratlab.data.store.load_prices") as mock_load:
        def side_effect(ticker, *args, **kwargs):
            if ticker == "AAPL":
                return sample_df
            raise ValueError(f"İndirme hatası: {ticker}")
        
        mock_load.side_effect = side_effect
        
        result = update_store(["AAPL", "FAIL"], "2023-01-01", "2023-01-10", root=temp_store)
        
        assert "AAPL" in result["yazilan"]
        assert "FAIL" in result["hatalar"]
        
        # 1d, 1w, 1mo klasörlerinde dosyalar oluşmalı
        for tf in ["1d", "1w", "1mo"]:
            assert (temp_store / tf / "AAPL.parquet").exists()

def test_query(temp_store, sample_df):
    """DuckDB sorgusunun depodaki dosyalardan veri getirdiğini doğrular."""
    from stratlab.data.store import write_prices, query
    
    write_prices("AAPL", sample_df, root=temp_store)
    write_prices("MSFT", sample_df.iloc[:5], root=temp_store)
    
    sql = "SELECT symbol, count(*) as n FROM fiyatlar WHERE timeframe = '1d' GROUP BY symbol ORDER BY symbol"
    res = query(sql, root=temp_store)
    
    assert len(res) == 2
    assert res.iloc[0]["symbol"] == "AAPL"
    assert res.iloc[0]["n"] == 10
    assert res.iloc[1]["symbol"] == "MSFT"
    assert res.iloc[1]["n"] == 5

def test_atomic_write(temp_store, sample_df):
    """Yazma sırasında hata olursa eski dosyanın korunduğunu doğrular."""
    from stratlab.data.store import write_prices
    
    # Önce dosyayı oluştur
    write_prices("AAPL", sample_df, root=temp_store)
    path = temp_store / "1d" / "AAPL.parquet"
    mtime_before = path.stat().st_mtime_ns
    
    # to_parquet hata verirse
    with patch("pandas.DataFrame.to_parquet", side_effect=RuntimeError("Yazma hatası")):
        with pytest.raises(RuntimeError):
            write_prices("AAPL", sample_df.iloc[:2], root=temp_store)
            
    # Dosya değişmemeli
    assert path.stat().st_mtime_ns == mtime_before



# --- İnceleme eki (Claude, G-063) ---


def test_unnamed_index_is_written_as_date_and_queryable(tmp_path):
    """Gerçek veride indeksin adı boş ya da 'Date' olabilir; depo her zaman 'date' yazar ve sorgu çalışır."""
    from stratlab.data.store import query, read_prices, write_prices

    idx = pd.bdate_range("2024-01-01", periods=5)
    for name, symbol in ((None, "AAA"), ("Date", "^BBB")):
        df = pd.DataFrame({"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 10.0}, index=idx.copy())
        df.index.name = name
        write_prices(symbol, df, root=tmp_path)
        assert read_prices(symbol, root=tmp_path).index.name == "date"
    out = query("SELECT symbol, count(*) AS n, min(date) AS ilk FROM fiyatlar GROUP BY 1 ORDER BY 1", root=tmp_path)
    assert out["symbol"].tolist() == ["AAA", "^BBB"]
    assert out["n"].tolist() == [5, 5]
