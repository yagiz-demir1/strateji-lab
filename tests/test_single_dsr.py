"""Tek testte deflated Sharpe (güvenilirlik denetimi 3, 07.12).

Karşılaştırma sayfasındaki hesapla aynı (`vela.results.history.comparison`): deneme sayısı ve geçmişteki Sharpe'ların
dağılımı. Geçmişte en az iki kayıt yoksa hesaplanmaz (None). Ağa çıkılmaz.
"""

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from vela.results import history
from vela.web.app import create_app

BASE = "http://127.0.0.1:8000"
OWN = {"Origin": BASE}
INDEX = pd.bdate_range("2016-01-01", "2023-12-29", name="date")


def code(n):
    return (f'@strateji(ad="Ortalama {n}", parametreler={{"n": {n}}})\ndef o(f, g, p):\n'
            '    return f.close > g.sma(p.n), f.close < g.sma(p.n)\n')


def frame(ticker):
    rng = np.random.default_rng(sum(map(ord, ticker)))
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, len(INDEX))))
    return pd.DataFrame({"open": close, "high": close * 1.004, "low": close * 0.996, "close": close,
                         "volume": 1000.0}, index=INDEX)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("VELA_HOLDOUT_START", "2030-01-01")
    db = tmp_path / "sonuc.sqlite"
    app = create_app(source=lambda t, s, e: frame(t), store_root=tmp_path / "depo", results_db=db)
    return TestClient(app, base_url=BASE), str(db)


def run_test(client, n):
    body = {"symbol": "GARAN.IS", "timeframe": "1d", "code": code(n), "cost_bps": 10, "period": "gelistirme"}
    response = client.post("/api/strategy/test", json=body, headers=OWN)
    assert response.status_code == 200, response.text
    return response.json()


def test_single_test_reports_deflated_sharpe_like_the_comparison(setup):
    client, db = setup
    first = run_test(client, 20)
    assert first["deflated_sharpe"] is None  # tek kayıtla Sharpe'ların dağılımı bilinmez
    run_test(client, 50)
    last = run_test(client, 100)
    assert 0.0 <= last["deflated_sharpe"] <= 1.0
    row = history.comparison(db, [last["history_id"]])[0]
    assert last["deflated_sharpe"] == pytest.approx(row["deflated_sharpe"])
    assert last["dsr_trials"] == row["n_trials"] >= 3
