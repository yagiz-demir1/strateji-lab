"""Hayatta kalma yanılgısı (güvenilirlik denetimi 2, 07.12): endeks üyelik geçmişi.

`veri/endeks_degisiklikleri.csv` (tarih, endeks, sembol, değişiklik "giris"/"cikis") günlük endeks kontrolüyle
dolar. Toplu testte endeks listesi seçilince eski üyeler de teste girer ve her sembol sadece üye olduğu günlerde
pozisyon alabilir. Kayıt başlamadan önceki günler için bugünkü üyeler kullanılır ve sonuç bunu not eder.
Ağa çıkılmaz.
"""

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from vela.data import membership
from vela.strategies.python_strategy import compile_strategy, lookahead_dates
from vela.web.app import create_app

BASE = "http://127.0.0.1:8000"
OWN = {"Origin": BASE}
ALWAYS = '@strateji(ad="Hep içeride", parametreler={})\ndef h(f, g, p):\n    return f.close > 0, f.close < 0\n'


def write_events(path, lines):
    path.write_text("date,index,symbol,change\n" + "".join(line + "\n" for line in lines), encoding="utf-8")
    return path


def test_no_events_means_current_members_all_the_time(tmp_path):
    path = write_events(tmp_path / "e.csv", [])
    dates = pd.bdate_range("2020-01-01", periods=5)
    assert membership.member_mask("BIST30", "GARAN.IS", dates, current=True, path=path).all()
    assert not membership.member_mask("BIST30", "XYZ.IS", dates, current=False, path=path).any()
    assert membership.former_members("BIST30", path=path) == []


def test_mask_follows_entries_and_exits(tmp_path):
    path = write_events(tmp_path / "e.csv", [
        "2027-03-01,BIST30,OLD.IS,cikis",
        "2027-03-01,BIST30,NEW.IS,giris",
        "2027-06-01,BIST30,OLD.IS,giris",
    ])
    dates = pd.DatetimeIndex(["2027-02-26", "2027-03-01", "2027-04-01", "2027-06-01"])
    old = membership.member_mask("BIST30", "OLD.IS", dates, current=True, path=path)
    new = membership.member_mask("BIST30", "NEW.IS", dates, current=True, path=path)
    assert old.tolist() == [True, False, False, True]  # çıktı, sonra geri girdi
    assert new.tolist() == [False, True, True, True]   # girdiği günden beri
    other = membership.member_mask("BIST100", "OLD.IS", dates, current=False, path=path)
    assert not other.any()  # başka endeksin kaydı karışmaz


def test_former_members_are_those_whose_last_change_is_exit(tmp_path):
    path = write_events(tmp_path / "e.csv", [
        "2027-03-01,BIST30,OLD.IS,cikis",
        "2027-03-01,BIST30,BACK.IS,cikis",
        "2027-06-01,BIST30,BACK.IS,giris",
        "2027-03-01,BIST100,OTHER.IS,cikis",
    ])
    assert membership.former_members("BIST30", path=path) == ["OLD.IS"]


def test_note_mentions_bias_before_recording_start(tmp_path):
    path = write_events(tmp_path / "e.csv", [])
    note = membership.survivorship_note("BIST30", pd.Timestamp("2015-01-01"), path=path)
    assert "hayatta kalma" in note and membership.RECORDING_START in note
    # G-360: uyarı ölçülen sapmayı söyler (S&P 500, 2006–2025: bugünkü üyeler yılda ~5–7 puan fazla gösterdi)
    assert "S&P 500" in note and "5–7 puan" in note and "Sharpe" in note
    assert membership.survivorship_note("Benim listem", pd.Timestamp("2015-01-01"), path=path) is None
    assert membership.survivorship_note("BIST30", pd.Timestamp(membership.RECORDING_START), path=path) is None


def test_repository_file_exists_and_is_valid():
    events = membership.load_events()
    assert list(events.columns) == ["date", "index", "symbol", "change"]
    assert set(events["change"]) <= {"giris", "cikis"}


# --- Toplu test ------------------------------------------------------------------------------------------------

INDEX = pd.bdate_range("2016-01-01", "2023-12-29", name="date")


def frame(ticker):
    rng = np.random.default_rng(sum(map(ord, ticker)))
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, len(INDEX))))
    return pd.DataFrame({"open": close, "high": close * 1.004, "low": close * 0.996, "close": close,
                         "volume": 1000.0}, index=INDEX)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("VELA_HOLDOUT_START", "2030-01-01")
    events = write_events(tmp_path / "degisiklikler.csv", [
        "2018-01-02,BIST30,GARAN.IS,giris",     # GARAN 2018'den beri üye
        "2020-01-02,BIST30,BINHO.IS,cikis",     # BINHO 2020'de çıktı (bugün BIST 30'da değil)
    ])
    monkeypatch.setenv("VELA_UYELIK_DOSYASI", str(events))

    def runner(code, frames, params=None, **kwargs):
        strategy = compile_strategy(code)
        return {"name": strategy.name, "params": strategy.params, "direction": strategy.direction,
                "positions": {s: strategy.positions(df) for s, df in frames.items()}, "errors": {},
                "lookahead": {s: lookahead_dates(strategy, frames[s]) for s in list(frames)[:1]}}

    app = create_app(source=lambda ticker, start, end: frame(ticker), store_root=tmp_path / "depo",
                     results_db=tmp_path / "sonuc.sqlite", research_runner=runner)
    return TestClient(app, base_url=BASE)


def test_batch_uses_point_in_time_members(client):
    from vela.data.symbols import get_symbol
    assert "BIST30" not in get_symbol("BINHO.IS")["indices"]  # örnek: bugün BIST 30'da olmayan BIST hissesi
    response = client.post("/api/strategy/batch", json={"code": ALWAYS, "universe": "BIST30", "cost_bps": 0},
                           headers=OWN)
    assert response.status_code == 200, response.text
    result = response.json()
    rows = {row["symbol"]: row for row in result["rows"]}
    assert "BINHO.IS" in rows  # eski üye teste girdi
    # BINHO çıkış gününün (2020-01-02) kapanışına kadar pozisyonda
    close = frame("BINHO.IS")["close"]
    held = close.loc[:"2020-01-02"]  # çıkış günü kapanışta satılır
    assert rows["BINHO.IS"]["total_return"] == pytest.approx(held.iloc[-1] / held.iloc[0] - 1, rel=1e-9)
    # GARAN 2018'den önce pozisyonsuz
    close = frame("GARAN.IS")["close"]
    assert rows["GARAN.IS"]["total_return"] == pytest.approx(close.iloc[-1] / close.loc["2018-01-02"] - 1, rel=1e-9)
    assert any("hayatta kalma" in note for note in result["notes"])
    assert any("eski üye" in note for note in result["notes"])
    # G-360: sayfa uyarıyı belirgin kutuda göstersin diye ayrıca döner
    assert "hayatta kalma" in result["survivorship"] and result["survivorship"] in result["notes"]


def test_user_list_has_no_membership_rule(client, tmp_path, monkeypatch):
    monkeypatch.setenv("VELA_IZLEME_DOSYASI", str(tmp_path / "liste.json"))
    assert client.put("/api/watchlists/Benim", json={"symbols": ["GARAN.IS"]}, headers=OWN).status_code == 200
    result = client.post("/api/strategy/batch", json={"code": ALWAYS, "universe": "Benim", "cost_bps": 0},
                         headers=OWN).json()
    close = frame("GARAN.IS")["close"]
    assert result["rows"][0]["total_return"] == pytest.approx(close.iloc[-1] / close.iloc[0] - 1, rel=1e-9)
    assert not any("hayatta kalma" in note for note in result["notes"])
    assert result.get("survivorship") is None
