"""G-070 kabul testi: strateji atölyesi (Claude yazdı, 29.11).

Görevin "Bitme şartı" bölümünden önceden yazıldı. Ajan bu dosyayı değiştiremez; kodu bu testleri de geçmeli.
`ui/workshop.py` yazılana kadar bütün dosya atlanır.
"""

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

workshop = pytest.importorskip("stratlab.ui.workshop")

PAGE = Path(__file__).resolve().parents[2] / "src" / "stratlab" / "ui" / "pages" / "4_Atolye.py"
GIRIS = "crosses_above(close, sma(close, 10))"
CIKIS = "crosses_below(close, sma(close, 10))"


def frame(close, start="2024-01-01"):
    close = pd.Series(close, index=pd.bdate_range(start, periods=len(close), name="date"), dtype=float)
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1000.0})


@pytest.fixture(autouse=True)
def card_dir(tmp_path, monkeypatch):
    path = tmp_path / "kartlar"
    monkeypatch.setenv("STRATLAB_STRATEJI_DIR", str(path))
    return path


def test_trade_list_two_trades_one_open():
    prices = frame([10, 11, 12, 13, 14])
    trades = workshop.trade_list(prices, pd.Series([0, 1, 1, 0, 1], index=prices.index))
    assert list(trades.columns) == ["giris_tarihi", "giris_fiyati", "cikis_tarihi", "cikis_fiyati", "yon", "getiri", "gun"]
    assert len(trades) == 2
    first, second = trades.iloc[0], trades.iloc[1]
    assert (first["giris_tarihi"], first["cikis_tarihi"]) == (prices.index[1], prices.index[3])
    assert (first["giris_fiyati"], first["cikis_fiyati"], first["yon"], first["gun"]) == (11.0, 13.0, "uzun", 2)
    assert first["getiri"] == pytest.approx(13 / 11 - 1)
    assert second["giris_tarihi"] == prices.index[4] and pd.isna(second["cikis_tarihi"]) and pd.isna(second["cikis_fiyati"])
    assert second["getiri"] == pytest.approx(0.0) and second["gun"] == 0


def test_trade_list_direction_flip_and_short_return():
    prices = frame([10, 11, 12, 9, 8])
    trades = workshop.trade_list(prices, pd.Series([0, 1, -1, -1, 0], index=prices.index))
    assert trades["yon"].tolist() == ["uzun", "kisa"]
    assert trades["giris_fiyati"].tolist() == [11.0, 12.0]
    assert trades["cikis_fiyati"].tolist() == [12.0, 8.0]
    assert trades["getiri"].tolist() == pytest.approx([12 / 11 - 1, 1 - 8 / 12])
    assert trades["gun"].tolist() == [1, 2]
    assert workshop.trade_list(prices, pd.Series(0, index=prices.index)).empty


def test_save_and_load_cards(card_dir):
    path = workshop.save_card("rsi_dip", "rsi(close, 14) < 30", "rsi(close, 14) > 50", "uzun", "Aşırı satımdan dönüş")
    assert path == card_dir / "rsi_dip.json"
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "name": "rsi_dip", "giris": "rsi(close, 14) < 30", "cikis": "rsi(close, 14) > 50", "yon": "uzun",
        "hypothesis": "Aşırı satımdan dönüş"}
    cards = workshop.load_cards()
    assert [c["name"] for c in cards] == ["rsi_dip"]
    assert cards[0]["giris"] == "rsi(close, 14) < 30"


@pytest.mark.parametrize("bad", [
    {"name": "rsi_dip"},                       # aynı ad (aşağıda önce kaydediliyor)
    {"name": "bozuk", "giris": "close[0] > 1"},
    {"name": "", },
    {"name": "../disari"},
    {"name": "a/b"},
    {"name": "yon", "yon": "yukari"},
])
def test_invalid_cards_raise_and_do_not_overwrite(bad, card_dir):
    workshop.save_card("rsi_dip", "rsi(close, 14) < 30", "rsi(close, 14) > 50", "uzun", "ilk")
    args = {"name": "x", "giris": "rsi(close, 14) < 30", "cikis": "rsi(close, 14) > 50", "yon": "uzun",
            "hypothesis": "h", **bad}
    with pytest.raises(ValueError):
        workshop.save_card(args["name"], args["giris"], args["cikis"], args["yon"], args["hypothesis"])
    assert json.loads((card_dir / "rsi_dip.json").read_text(encoding="utf-8"))["hypothesis"] == "ilk"
    assert sorted(p.name for p in card_dir.iterdir()) == ["rsi_dip.json"]


def test_page_runs_logs_trial_and_saves_card(monkeypatch, card_dir):
    import stratlab.ui.logic as logic

    rng = np.random.default_rng(70)
    prices = frame(100 * np.exp(np.cumsum(rng.normal(0, 0.015, 600))), start="2020-01-01")
    monkeypatch.setattr(logic, "load_prices", lambda ticker, start, end, **kwargs: prices)

    at = AppTest.from_file(str(PAGE), default_timeout=30)
    at.run()
    assert not at.exception
    at.text_input(key="atolye_giris").input(GIRIS)
    at.text_input(key="atolye_cikis").input(CIKIS)
    at.button(key="atolye_run").click()
    at.run()
    assert not at.exception
    assert not at.error, [e.value for e in at.error]
    frames = [d.value for d in at.dataframe]
    assert any("giris_tarihi" in f.columns and len(f) >= 1 for f in frames), "işlem listesi görünmedi"
    assert len(at.dataframe) + len(at.table) >= 2, "metrik tablosu görünmedi"

    import os
    with sqlite3.connect(os.environ["STRATLAB_DB"]) as conn:
        assert conn.execute("SELECT COUNT(*) FROM trials WHERE source = 'atolye'").fetchone()[0] == 1

    at.text_input(key="atolye_kart_adi").input("kesisim")
    at.text_area(key="atolye_hipotez").input("Kısa ortalama kesişimi trendi yakalar.")
    at.button(key="atolye_kaydet").click()
    at.run()
    assert not at.exception
    card = json.loads((card_dir / "kesisim.json").read_text(encoding="utf-8"))
    assert (card["giris"], card["cikis"]) == (GIRIS, CIKIS)
