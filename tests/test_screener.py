"""Tarayıcı (Screener) birim testleri (G-068)."""

import pandas as pd
import pytest
from stratlab.data.store import write_prices
from stratlab.scan.screener import scan


@pytest.fixture
def mock_store(tmp_path):
    """Testler için 3 sembollük sahte veri deposu oluşturur."""
    # A: Koşula uyar (close=110, SMA2=105), SMA3=103.3
    df_a = pd.DataFrame({
        "open": [100, 100, 100],
        "high": [110, 110, 120],
        "low": [90, 90, 100],
        "close": [100, 100, 110],
        "volume": [1000, 1000, 1000]
    }, index=pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]))
    
    # B: Koşula uymaz (close=90, SMA2=95), SMA3=96.6
    df_b = pd.DataFrame({
        "open": [100, 100, 100],
        "high": [110, 110, 100],
        "low": [90, 90, 80],
        "close": [100, 100, 90],
        "volume": [1000, 1000, 1000]
    }, index=pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]))

    # C: Koşula uyar (close=120, SMA2=110), SMA3=106.6
    df_c = pd.DataFrame({
        "open": [100, 100, 100],
        "high": [110, 120, 130],
        "low": [90, 100, 110],
        "close": [100, 100, 120],
        "volume": [1000, 1000, 1000]
    }, index=pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]))

    write_prices("A", df_a, root=tmp_path)
    write_prices("B", df_b, root=tmp_path)
    write_prices("C", df_c, root=tmp_path)
    
    return tmp_path


def test_scan_basic_filtering(mock_store):
    """Koşula uyan sembollerin doğru süzüldüğünü ve ek sütunların hesaplandığını doğrular."""
    symbols = ["A", "B", "C"]
    condition = "close > sma(close, 2)"
    columns = {"SMA3": "sma(close, 3)"}
    
    results = scan(symbols, condition, columns=columns, root=mock_store)
    
    # Sadece A ve C dönmeli
    assert list(results["symbol"]) == ["A", "C"]
    assert len(results) == 2
    
    # Değerleri kontrol et (son gün verisi)
    row_a = results[results["symbol"] == "A"].iloc[0]
    assert row_a["close"] == 110
    assert row_a["SMA3"] == pytest.approx(103.33, rel=1e-2)
    
    row_c = results[results["symbol"] == "C"].iloc[0]
    assert row_c["close" ] == 120
    assert row_c["SMA3"] == pytest.approx(106.66, rel=1e-2)


def test_scan_no_lookahead(mock_store):
    """asof tarihinden sonraki verilerin sonucu etkilemediğini doğrular."""
    symbols = ["A"]
    # 2024-01-02'de close=100, SMA2=100 (match=False if strict >)
    condition = "close > sma(close, 2)"
    
    # Normalde son günde (03) True idi. 02 tarihinde False olmalı.
    res = scan(symbols, condition, asof="2024-01-02", root=mock_store)
    assert len(res) == 0
    
    # 02 tarihinde 'close >= sma(close, 2)' yaparsak A gelmeli (formula Eq'ye izin vermediği için >= kullanıldı)
    res_match = scan(symbols, "close >= sma(close, 2)", asof="2024-01-02", root=mock_store)
    assert len(res_match) == 1
    assert res_match.iloc[0]["date"] == "2024-01-02"


def test_scan_error_handling(mock_store):
    """Verisi olmayan veya hata veren sembollerin errors alanına yazıldığını doğrular."""
    # 'D' sembolü yok
    results = scan(["A", "D"], "close > 0", root=mock_store)
    
    assert "A" in list(results["symbol"])
    assert "D" not in list(results["symbol"])
    assert "D" in results.attrs["errors"]
    assert "bulunamadı" in results.attrs["errors"]["D"].lower()


def test_non_boolean_condition_raises(mock_store):
    """İnceleme (Claude, 29.11): "close + 1" her sembolde doğru sayılıyordu."""
    with pytest.raises(ValueError, match="mantıksal"):
        scan(["A", "B", "C"], "close + 1", root=mock_store)
