"""Piyasa özeti API'si (06.12; Yağız: ekrandan kullanılamayan G-134'ü ekrana getirmek). Ağa çıkılmaz."""

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from vela.web.app import create_app

INDEX = pd.bdate_range("2025-01-01", "2026-12-04", name="date")


def source(ticker, start, end):
    if ticker == "GC=F":
        raise RuntimeError("kaynak cevap vermedi")
    close = np.linspace(100, 200, len(INDEX))
    return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1.0},
                        index=INDEX)


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(source=source, store_root=tmp_path / "depo", results_db=tmp_path / "s.sqlite"))


def test_group_rows_have_changes_and_sparkline(client):
    body = client.get("/api/market-summary", params={"group": "endeksler"}).json()
    assert body["title"] == "Endeksler"
    symbols = [row["symbol"] for row in body["rows"]]
    assert "XU100.IS" in symbols and "^GSPC" in symbols
    row = body["rows"][0]
    assert row["last"] == pytest.approx(200.0) and row["last_date"] == "2026-12-04"
    assert 0 < row["1g"] < row["1h"] < row["1a"] < row["3a"] < row["1y"]  # düzenli yükselen seri
    assert row["ybb"] is not None and row["name"] and row["currency"]
    assert 2 <= len(row["spark"]) <= 60 and row["spark"][-1] == pytest.approx(200.0)
    assert client.get("/api/market-summary", params={"group": "hisseler"}).status_code == 400


def test_bond_yield_group_reports_changes_in_points(client):
    """07.12: tahvil getirileri ayrı grup; değişimler oran değil puan (birim alanı `unit`)."""
    body = client.get("/api/market-summary", params={"group": "tahvil"}).json()
    assert body["title"] == "Tahvil getirileri"
    rows = {row["symbol"]: row for row in body["rows"]}
    assert set(rows) == {"^IRX", "^FVX", "^TNX", "^TYX"}
    row = rows["^TNX"]
    step = 100 / (len(INDEX) - 1)  # düzenli yükselen seride günlük fark
    assert row["unit"] == "puan" and row["1g"] == pytest.approx(step)
    assert row["1h"] == pytest.approx(5 * step)  # bir hafta = 5 iş günü
    # Diğer gruplarda birim oran.
    index_row = client.get("/api/market-summary", params={"group": "endeksler"}).json()["rows"][0]
    assert index_row["unit"] == "oran"


def test_one_failing_symbol_does_not_break_the_group(client):
    rows = {row["symbol"]: row for row in client.get("/api/market-summary", params={"group": "emtia"}).json()["rows"]}
    assert "Veri alınamadı" in rows["GC=F"]["error"] and "last" not in rows["GC=F"]
    assert rows["CL=F"]["last"] == pytest.approx(200.0)


def test_policy_rates(client, tmp_path, monkeypatch):
    rows = {row["currency"]: row for row in client.get("/api/market-summary/rates").json()}
    assert set(rows) == {"TRY", "USD", "EUR"} and rows["TRY"]["rate"] is None  # testlerde faiz klasörü boş
    folder = tmp_path / "faiz"
    folder.mkdir()
    (folder / "TRY.csv").write_text("date,annual_pct\n2024-03-22,50\n2024-12-27,47.5\n", encoding="utf-8")
    monkeypatch.setenv("VELA_FAIZ_DIR", str(folder))
    rows = {row["currency"]: row for row in client.get("/api/market-summary/rates").json()}
    assert rows["TRY"] == {"currency": "TRY", "title": "Türkiye (TCMB)", "rate": 47.5, "since": "2024-12-27",
                           "previous": 50.0, "change": -2.5}
