"""Tarayıcı testlerinin sahte finansal kaynağı (G-088'in bölünmesi, 01.12; Claude).

Finansallar ekranı görevleri (G-090…G-092) bu verinin değerlerine dayanır: THYAO.IS'te piyasa değeri 404 milyar ₺,
F/K 4,1; yıllık sütunlar 2022–2024, çeyreklik 2025 Ç2–Ç3; FAVÖK satırı ve temettü verimi yok ("–" denemesi için).
Tarayıcı açmaz, sadece API'ye bakar.
"""

from fastapi.testclient import TestClient
from sunucu import FAILING_SYMBOLS, fake_financials_source, fake_source

from vela.web.app import create_app


def client(tmp_path):
    return TestClient(create_app(source=fake_source, store_root=tmp_path, financials_source=fake_financials_source))


def test_annual_financials_of_the_fake_source(tmp_path):
    data = client(tmp_path).get("/api/financials", params={"symbol": "THYAO.IS"}).json()
    assert data["available"] is True
    assert data["currency"] == "TRY"
    assert data["columns"] == ["2022", "2023", "2024"]
    rows = {row["key"]: row["values"] for row in data["income"]}
    assert rows["revenue"] == [260e9, 474e9, 690e9]
    assert rows["ebitda"] == [None, None, None]  # eksik kalem
    stats = data["stats"]
    assert stats["market_cap"] == 404e9
    assert stats["pe"] == 4.1
    assert stats["dividend_yield"] is None  # eksik oran
    assert round(stats["net_margin"], 3) == round(227e9 / 690e9, 3)


def test_quarterly_financials_of_the_fake_source(tmp_path):
    data = client(tmp_path).get("/api/financials", params={"symbol": "THYAO.IS", "period": "quarterly"}).json()
    assert data["columns"] == ["2025 Ç2", "2025 Ç3"]
    assert {row["key"]: row["values"] for row in data["balance"]}["equity"] == [520e9, 545e9]


def test_other_stocks_get_data_and_index_gets_a_message(tmp_path):
    api = client(tmp_path)
    assert api.get("/api/financials", params={"symbol": "AAPL"}).json()["currency"] == "USD"
    index = api.get("/api/financials", params={"symbol": "XU100.IS"}).json()
    assert index["available"] is False and index["message"]


def test_failing_symbol_gives_502(tmp_path):
    symbol = next(iter(FAILING_SYMBOLS))
    assert client(tmp_path).get("/api/financials", params={"symbol": symbol}).status_code == 502


# G-204: benzer şirketlerle karşılaştırma
def test_peers_of_the_fake_source(tmp_path):
    data = client(tmp_path).get("/api/financials/peers",
                                params={"symbol": "THYAO.IS", "extra": "AAPL,SNDK"}).json()
    assert data["sector"] == "Ulaştırma"
    assert [row["symbol"] for row in data["rows"]] == ["THYAO.IS", "PGSUS.IS", "TAVHL.IS", "GRSEL.IS", "AAPL"]
    assert data["rows"][0]["selected"] is True
    assert [f["symbol"] for f in data["failed"]] == ["SNDK"]
    assert data["median"]["pe"] == 4.1


def test_peers_errors(tmp_path):
    api = client(tmp_path)
    assert api.get("/api/financials/peers", params={"symbol": "YOKBU"}).status_code == 404
    assert api.get("/api/financials/peers", params={"symbol": "AAPL", "period": "aylik"}).status_code == 400
    assert api.get("/api/financials/peers", params={"symbol": "SNDK"}).status_code == 502
    assert api.get("/api/financials/peers", params={"symbol": "XU100.IS"}).json()["available"] is False
