"""G-130: stratejinin bugünkü durumu (listenin her sembolünde)."""

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from stratlab.strategies.python_strategy import compile_strategy
from stratlab.ui import watchlists
from stratlab.web.app import create_app

BASE = "http://127.0.0.1:8000"
OWN = {"Origin": BASE}
MA = '@strateji(ad="Ortalama üstü", parametreler={"n": 20})\ndef o(f, g, p):\n    return f.close > g.sma(p.n), f.close < g.sma(p.n)\n'
INDEX = pd.bdate_range("2024-01-01", "2026-12-04", name="date")


def source(ticker, start, end):
    if ticker == "ISCTR.IS":
        return pd.DataFrame()
    trend = 1.0 if ticker == "GARAN.IS" else -1.0
    close = 100 + trend * np.arange(len(INDEX)) * 0.1
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0}, index=INDEX)


@pytest.fixture
def client(tmp_path):
    calls = []

    def runner(code, frames, params=None, **kwargs):
        calls.append(sorted(frames))
        strategy = compile_strategy(code)
        return {"name": strategy.name, "params": strategy.params, "direction": strategy.direction,
                "positions": {s: strategy.positions(df, **(params or {})) for s, df in frames.items()},
                "errors": {}, "lookahead": {}}

    watchlists.save_watchlist("Durum listesi", ["GARAN.IS", "AKBNK.IS", "ISCTR.IS"])
    app = create_app(source=source, store_root=tmp_path / "depo", results_db=tmp_path / "s.sqlite",
                     research_runner=runner)
    c = TestClient(app, base_url=BASE)
    c.calls = calls
    return c


def test_status_rows_summary_and_failed_symbols(client):
    response = client.post("/api/strategy/status", json={"code": MA, "universe": "Durum listesi"}, headers=OWN)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["name"] == "Ortalama üstü" and data["universe"] == "Durum listesi"
    rows = {row["symbol"]: row for row in data["rows"]}
    assert list(rows) == ["GARAN.IS", "AKBNK.IS", "ISCTR.IS"]
    assert rows["GARAN.IS"]["status"]["state"] == "uzun"
    assert rows["GARAN.IS"]["status"]["last_date"] == "2026-12-04"  # final dönemi dahil bütün veri
    assert rows["AKBNK.IS"]["status"]["state"] == "nakit"
    assert rows["ISCTR.IS"]["status"] is None and rows["ISCTR.IS"]["error"]
    assert data["summary"] == {"uzun": 1, "kisa": 0, "nakit": 1, "changed_today": 0, "errors": 1}
    assert data["as_of"] == "2026-12-04"
    assert data["notes"] and "deneme sayılmaz" in data["notes"][0]
    assert client.calls == [["AKBNK.IS", "GARAN.IS"]]  # verisi olmayan sembol çalıştırılmaz


def test_status_is_not_recorded_as_a_trial_or_history(client):
    client.post("/api/strategy/status", json={"code": MA, "universe": "Durum listesi"}, headers=OWN)
    assert client.get("/api/history").json() == []


def test_params_are_passed(client):
    body = {"code": MA, "universe": "Durum listesi", "params": {"n": 5}}
    assert client.post("/api/strategy/status", json=body, headers=OWN).json()["params"] == {"n": 20}


def test_errors(client):
    assert client.post("/api/strategy/status", json={"code": MA, "universe": "Durum listesi"},
                       headers={"Origin": "http://kotu.example"}).status_code == 403
    bad = client.post("/api/strategy/status", json={"code": "import os", "universe": "Durum listesi"}, headers=OWN)
    assert bad.status_code == 400 and "os" in bad.json()["detail"]
    unknown = client.post("/api/strategy/status", json={"code": MA, "universe": "Yok"}, headers=OWN)
    assert unknown.status_code == 400
