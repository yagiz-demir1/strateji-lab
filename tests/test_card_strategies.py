"""Kart stratejileri birim testleri (G-072)."""
import json
import pytest
import pandas as pd
from stratlab.strategies import registry
from stratlab.strategies.card_strategies import load_card_strategies, runnable_strategies

@pytest.fixture(autouse=True)
def isolated_registry(monkeypatch):
    """Kayıt sistemini testler arasında izole eder."""
    monkeypatch.setattr(registry, "_REGISTRY", dict(registry._REGISTRY))

def test_load_and_register_card(tmp_path, monkeypatch):
    folder = tmp_path / "cards"
    folder.mkdir()
    card = {"name": "test_rsi", "giris": "rsi(close, 14) < 30", "cikis": "rsi(close, 14) > 70", "yon": "uzun", "hypothesis": "RSI dip"}
    (folder / "test.json").write_text(json.dumps(card), encoding="utf-8")
    
    monkeypatch.setenv("STRATLAB_STRATEJI_DIR", str(folder))
    loaded = load_card_strategies()
    
    assert "kart:test_rsi" in loaded
    defn = registry.get("kart:test_rsi")
    assert defn.card.hypothesis == "RSI dip"
    
    # Sahte veriyle pozisyon testi
    prices = pd.DataFrame({"close": [10.0] * 30}, index=pd.date_range("2020-01-01", periods=30))
    pos = defn.func(prices)
    assert len(pos) == 30

def test_duplicate_loading_is_harmless(tmp_path, monkeypatch):
    folder = tmp_path / "cards"
    folder.mkdir()
    card = {"name": "test_rsi", "giris": "rsi(close, 14) < 30", "cikis": "rsi(close, 14) > 70", "yon": "uzun"}
    (folder / "test.json").write_text(json.dumps(card), encoding="utf-8")
    
    monkeypatch.setenv("STRATLAB_STRATEJI_DIR", str(folder))
    load_card_strategies()
    load_card_strategies() # Hata vermemeli
    assert registry.names().count("kart:test_rsi") == 1

def test_collision_raises_error(tmp_path, monkeypatch):
    folder = tmp_path / "cards"
    folder.mkdir()
    card1 = {"name": "test", "giris": "close > 1", "cikis": "close < 1", "yon": "uzun"}
    card2 = {"name": "test", "giris": "close > 2", "cikis": "close < 2", "yon": "uzun"}
    (folder / "a.json").write_text(json.dumps(card1), encoding="utf-8")
    (folder / "b.json").write_text(json.dumps(card2), encoding="utf-8")
    
    monkeypatch.setenv("STRATLAB_STRATEJI_DIR", str(folder))
    with pytest.raises(ValueError, match="farklı bir kart") :
        load_card_strategies()

def test_runnable_strategies_filtering():
    # kural, formul ve kombinasyon (boşken) elenmeli
    names = runnable_strategies()
    assert "ma_crossover" in names
    assert "formul" not in names
    assert "kural" not in names
    assert "kombinasyon" not in names


def test_card_using_volume_and_long_windows_loads(tmp_path):
    """Claude incelemesi: formül denemesi sadece kapanışlı 2 günlük tabloyla yapılınca hacim kullanan kart "hatalı"
    sayılıyordu. Deneme 300 iş günlük OHLCV tablosunda yapılır."""
    card = {"name": "hacim", "giris": "volume > sma(volume, 20) and close > sma(close, 200)",
            "cikis": "close < sma(close, 200)", "yon": "uzun", "hypothesis": ""}
    (tmp_path / "hacim.json").write_text(json.dumps(card), encoding="utf-8")
    assert load_card_strategies(tmp_path) == ["kart:hacim"]
    defn = registry.get("kart:hacim")
    assert defn.card.rules == [card["giris"], card["cikis"]]
    # Aynı kart tekrar yüklenince atlanır; hipotez değişse de aynı kart sayılır (aynı formüller ve yön).
    (tmp_path / "hacim.json").write_text(json.dumps({**card, "hypothesis": "yeni"}), encoding="utf-8")
    assert load_card_strategies(tmp_path) == []
    assert "kart:hacim" in runnable_strategies()
