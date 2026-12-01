"""Atölye (Workshop) modülü testleri (G-070)."""

import pandas as pd
import pytest
from stratlab.ui import workshop

def create_prices(closes):
    index = pd.date_range("2024-01-01", periods=len(closes), freq="B")
    return pd.DataFrame({"close": closes}, index=index)

def test_trade_list_basic_long():
    # Kapanışlar ve pozisyonlar
    prices = create_prices([10, 11, 12, 13, 12, 11])
    # index: 0,  1,  2,  3,  4,  5
    # pos:   0,  1,  1,  0,  0,  0
    positions = pd.Series([0, 1, 1, 0, 0, 0], index=prices.index)
    
    trades = workshop.trade_list(prices, positions)
    assert len(trades) == 1
    t = trades.iloc[0]
    assert t["giris_tarihi"] == prices.index[1]
    assert t["giris_fiyati"] == 11.0
    assert t["cikis_tarihi"] == prices.index[3]
    assert t["cikis_fiyati"] == 13.0
    assert t["yon"] == "uzun"
    assert t["gun"] == 2 # index 3 - 1
    assert t["getiri"] == pytest.approx(13/11 - 1)

def test_trade_list_flip_long_to_short():
    prices = create_prices([10, 11, 10, 9])
    # index: 0,  1,  2,  3
    # pos:   0,  1, -1,  0
    positions = pd.Series([0, 1, -1, 0], index=prices.index)
    
    trades = workshop.trade_list(prices, positions)
    assert len(trades) == 2
    
    # İlk işlem (uzun)
    t1 = trades.iloc[0]
    assert t1["yon"] == "uzun"
    assert t1["giris_fiyati"] == 11.0 # i=1
    assert t1["cikis_fiyati"] == 10.0 # i=2
    assert t1["gun"] == 1
    
    # İkinci işlem (kısa)
    t2 = trades.iloc[1]
    assert t2["yon"] == "kisa"
    assert t2["giris_fiyati"] == 10.0 # i=2
    assert t2["cikis_fiyati"] == 9.0  # i=3
    assert t2["gun"] == 1
    assert t2["getiri"] == pytest.approx(1 - 9/10)

def test_trade_list_open_trade():
    # 3 gün açık kalan bir işlem
    prices = create_prices([10, 11, 12, 13])
    positions = pd.Series([0, 1, 1, 1], index=prices.index)
    
    trades = workshop.trade_list(prices, positions)
    assert len(trades) == 1
    t = trades.iloc[0]
    assert t["giris_fiyati"] == 11.0
    assert pd.isna(t["cikis_tarihi"])
    assert t["gun"] == 2 # index 3 - 1
    assert t["getiri"] == pytest.approx(13/11 - 1)

def test_save_and_load_cards(tmp_path, monkeypatch):
    monkeypatch.setenv("STRATLAB_STRATEJI_DIR", str(tmp_path))
    
    # Geçerli kayıt
    workshop.save_card("rsi_70", "rsi(close, 14) > 70", "rsi(close, 14) < 50", "kisa", "Tepeden dönüş")
    
    # Aynı isim hatası
    with pytest.raises(ValueError, match="zaten var"):
        workshop.save_card("rsi_70", "rsi(close, 14) > 70", "rsi(close, 14) < 50", "uzun", "...")
        
    # Geçersiz isim
    with pytest.raises(ValueError, match="Geçersiz kart adı"):
        workshop.save_card("../riskli", "...", "...", "uzun", "...")
        
    # Hatalı formül
    with pytest.raises(ValueError, match="Geçersiz formül"):
        workshop.save_card("hata", "close +++ 10", "close < 10", "uzun", "...")

    # Yükleme
    cards = workshop.load_cards()
    assert len(cards) == 1
    assert cards[0]["name"] == "rsi_70"
    assert cards[0]["yon"] == "kisa"


@pytest.mark.parametrize("name", ["a:b", "a*b", "a?b", 'a"b', "a<b", "a>b", "a|b", "  "])
def test_card_name_must_be_a_valid_file_name_on_windows(tmp_path, name):
    """Windows programında (StratejiLab.exe) da kaydedilebilsin: Windows'un dosya adında kabul etmediği karakterler."""
    with pytest.raises(ValueError, match="Geçersiz kart adı"):
        workshop.save_card(name, "close > 0", "close < 0", "uzun", "", directory=tmp_path)

