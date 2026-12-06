"""Kendi göstergeleri: kayıt, deneme ve grafikte hesap (06.12; Yağız: ekrandan kullanılamayan G-132'yi ekrana
getirmek). Ağa çıkılmaz; kod ayrı süreçte çalışır."""

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from vela.ui import saved_indicators
from vela.web.app import create_app

BASE = "http://127.0.0.1:8000"
OWN = {"Origin": BASE}
INDEX = pd.bdate_range("2026-06-01", "2026-12-04", name="date")
CLOSE = 100 + 10 * np.sin(np.arange(len(INDEX)) / 7)

CODE = '''@gosterge(ad="Yumuşak RSI", parametreler={"n": 14, "yumusatma": 3}, panel="alt", seviyeler=[30, 70])
def yumusak(f, g, p):
    return g.rsi(p.n).rolling(p.yumusatma).mean()
'''
BANDS = '''@gosterge(ad="Kanal", parametreler={"n": 10, "kat": 1.5}, panel="fiyat")
def kanal(f, g, p):
    orta = f.close.rolling(p.n).mean()
    return {"ust": orta * (1 + p.kat / 100), "alt": orta * (1 - p.kat / 100)}
'''
PEEK = '''@gosterge(ad="Gelecek")
def gelecek(f, g, p):
    return f.close.shift(-1)
'''


def frame(ticker: str) -> pd.DataFrame:
    return pd.DataFrame({"open": CLOSE, "high": CLOSE + 1, "low": CLOSE - 1, "close": CLOSE, "volume": 1000.0},
                        index=INDEX)


@pytest.fixture
def client(tmp_path):
    app = create_app(source=lambda ticker, start, end: frame(ticker), store_root=tmp_path / "depo",
                     results_db=tmp_path / "sonuc.sqlite")
    return TestClient(app, base_url=BASE)


def save(client, code, overwrite=False):
    return client.post("/api/custom-indicators", json={"code": code, "overwrite": overwrite}, headers=OWN)


def test_header_is_read_without_running_the_code():
    assert saved_indicators.read_header(CODE) == {"name": "Yumuşak RSI", "panel": "alt",
                                                  "params": {"n": 14, "yumusatma": 3}, "levels": [30.0, 70.0]}
    with pytest.raises(ValueError, match="@gosterge"):
        saved_indicators.read_header("def f(f, g, p):\n    return f.close\n")
    with pytest.raises(ValueError, match="sabit"):
        saved_indicators.read_header('@gosterge(ad="A", parametreler={"n": x})\ndef f(f, g, p):\n    return 1\n')
    with pytest.raises(ValueError, match="panel"):
        saved_indicators.read_header('@gosterge(ad="A", panel="yan")\ndef f(f, g, p):\n    return 1\n')


def test_save_list_load_and_delete(client):
    assert save(client, CODE).json() == {"file": "yumusak-rsi", "name": "Yumuşak RSI"}
    assert save(client, CODE).status_code == 409  # aynı ad
    assert save(client, CODE, overwrite=True).status_code == 200
    assert save(client, "import os\n" + CODE).status_code == 400  # izin verilmeyen içe aktarma
    items = client.get("/api/custom-indicators").json()
    assert [i["file"] for i in items] == ["yumusak-rsi"] and items[0]["levels"] == [30.0, 70.0]
    assert client.get("/api/custom-indicators/yumusak-rsi").json()["code"] == CODE
    assert client.post("/api/custom-indicators", json={"code": CODE},
                       headers={"Origin": "http://kotu.example"}).status_code == 403
    assert client.delete("/api/custom-indicators/yumusak-rsi", headers=OWN).status_code == 200
    assert client.get("/api/custom-indicators/yumusak-rsi").status_code == 404


def test_saved_indicator_is_listed_and_drawn_like_a_builtin(client):
    save(client, CODE)
    save(client, BANDS)
    defs = {d["name"]: d for d in client.get("/api/indicators").json()}
    assert "rsi" in defs  # yerleşikler duruyor
    rsi = defs["ozel:yumusak-rsi"]
    assert rsi["title"] == "Yumuşak RSI" and rsi["display"] == "panel" and rsi["levels"] == [30.0, 70.0]
    assert rsi["params"]["n"]["type"] == "int" and rsi["params"]["n"]["default"] == 14
    assert defs["ozel:kanal"]["display"] == "fiyat" and defs["ozel:kanal"]["params"]["kat"]["type"] == "float"

    body = client.get("/api/indicator", params={"symbol": "AAPL", "name": "ozel:yumusak-rsi", "n": 7}).json()
    assert body["outputs"] == ["deger"] and body["params"] == {"n": 7, "yumusatma": 3}
    points = body["series"][0]["points"]
    assert 0 < len(points) < len(INDEX) and all(0 <= p["value"] <= 100 for p in points)
    bands = client.get("/api/indicator", params={"symbol": "AAPL", "name": "ozel:kanal"}).json()
    assert bands["outputs"] == ["ust", "alt"] and bands["display"] == "fiyat"
    upper, lower = (s["points"][-1]["value"] for s in bands["series"])
    assert upper > lower

    bad = client.get("/api/indicator", params={"symbol": "AAPL", "name": "ozel:kanal", "m": 3})
    assert bad.status_code == 400 and "Bilinmeyen parametre" in bad.json()["detail"]
    assert client.get("/api/indicator", params={"symbol": "AAPL", "name": "ozel:yok"}).status_code == 404


def test_try_runs_unsaved_code_and_reports_lookahead(client):
    body = client.post("/api/custom-indicators/try", json={"code": BANDS, "symbol": "AAPL"}, headers=OWN).json()
    assert body["name"] == "Kanal" and body["outputs"] == ["ust", "alt"] and body["lookahead"] == 0
    assert body["date"] == "2026-12-04" and body["last"]["ust"] > body["last"]["alt"]
    peek = client.post("/api/custom-indicators/try", json={"code": PEEK, "symbol": "AAPL"}, headers=OWN).json()
    assert peek["lookahead"] > 0 and peek["lookahead_first"]
    broken = client.post("/api/custom-indicators/try", json={"code": CODE.replace("p.n", "p.yok"),
                                                              "symbol": "AAPL"}, headers=OWN)
    assert broken.status_code == 400 and "çalışırken" in broken.json()["detail"]
    assert client.post("/api/custom-indicators/try", json={"code": CODE, "symbol": "YOK"},
                       headers=OWN).status_code == 404
    assert saved_indicators.list_indicators() == []  # deneme kaydetmez
