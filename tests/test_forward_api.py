"""İleri test günlüğü API'si (06.12; Yağız: ekrandan kullanılamayan G-053 günlüğünü ekrana getirmek)."""

import os
import time

import pytest
from fastapi.testclient import TestClient

from vela.web import forward_api
from vela.web.app import create_app

HEADER = "asof,ticker,strategy,params,position,close,prev_date,prev_close,code_version,recorded_at"
P = '"{""fast"": 50, ""slow"": 200}"'
JOURNAL = "\n".join([
    HEADER,
    f"2026-12-01,AAPL,ma_crossover,{P},1.0,100.0,2026-11-30,99.0,v,t",
    f"2026-12-01,MSFT,ma_crossover,{P},0.0,200.0,2026-11-30,199.0,v,t",
    f"2026-12-02,AAPL,ma_crossover,{P},1.0,110.0,2026-12-01,100.0,v,t",
    f"2026-12-02,MSFT,ma_crossover,{P},1.0,220.0,2026-12-01,200.0,v,t",
    f"2026-12-03,AAPL,ma_crossover,{P},0.0,121.0,2026-12-02,110.0,v,t",
    f"2026-12-03,MSFT,ma_crossover,{P},1.0,209.0,2026-12-02,220.0,v,t",
]) + "\n"


def make_client(tmp_path, fetch):
    return TestClient(create_app(store_root=tmp_path / "depo", results_db=tmp_path / "s.sqlite",
                                 forward_fetch=fetch))


def test_journal_is_downloaded_once_and_summarized(tmp_path):
    calls = []

    def fetch():
        calls.append(1)
        return JOURNAL

    client = make_client(tmp_path, fetch)
    body = client.get("/api/forward").json()
    assert body["available"] and body["warning"] is None
    assert (body["first"], body["last"], body["days"]) == ("2026-12-01", "2026-12-03", 3)
    rows = {row["ticker"]: row for row in body["rows"]}
    # AAPL: iki gün de pozisyonda → %10 ve %10; MSFT: ilk gün nakit, ikinci gün pozisyonda → 0 ve −%5.
    assert rows["AAPL"]["strat_return"] == pytest.approx(0.21) and rows["AAPL"]["bench_return"] == pytest.approx(0.21)
    assert rows["MSFT"]["strat_return"] == pytest.approx(-0.05)
    assert rows["MSFT"]["bench_return"] == pytest.approx(220 / 200 * 209 / 220 - 1)
    assert rows["AAPL"]["position"] == 0.0 and rows["MSFT"]["position"] == 1.0 and rows["AAPL"]["days"] == 3
    assert rows["AAPL"]["name"] == "Apple" or rows["AAPL"]["name"]  # sembol listesindeki ad
    (strategy,) = body["strategies"]
    assert strategy["title"].startswith("Ortalama kesişimi") and strategy["count"] == 2
    assert strategy["in_position"] == 1
    assert strategy["strat_return"] == pytest.approx((0.21 - 0.05) / 2)
    assert [point["date"] for point in strategy["curve"]] == ["2026-12-01", "2026-12-02", "2026-12-03"]
    assert strategy["curve"][0] == {"date": "2026-12-01", "strat": 1.0, "bench": 1.0}

    client.get("/api/forward")
    assert len(calls) == 1  # taze dosya yeniden indirilmez
    client.get("/api/forward", params={"refresh": "true"})
    assert len(calls) == 2
    old = time.time() - (forward_api.STALE_HOURS + 1) * 3600
    os.utime(forward_api.journal_path(), (old, old))
    client.get("/api/forward")
    assert len(calls) == 3  # eskiyen dosya yenilenir


def test_without_internet_the_local_copy_is_shown_with_a_warning(tmp_path):
    def offline():
        raise OSError("ağ yok")

    client = make_client(tmp_path, offline)
    body = client.get("/api/forward").json()
    assert body["available"] is False and "alınamadı" in body["warning"] and body["rows"] == []
    forward_api.save_journal(JOURNAL, forward_api.journal_path())
    body = client.get("/api/forward", params={"refresh": "true"}).json()
    assert body["available"] and body["days"] == 3 and "ağ yok" in body["warning"]


def test_a_wrong_download_is_not_written(tmp_path):
    client = make_client(tmp_path, lambda: "<html>404</html>")
    body = client.get("/api/forward").json()
    assert body["available"] is False and "beklenen biçimde değil" in body["warning"]
    assert not forward_api.journal_path().exists()
