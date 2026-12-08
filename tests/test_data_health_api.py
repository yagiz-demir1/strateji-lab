"""Veri sağlığı API'si (G-136): `GET /api/data-health?universe=...&refresh=...`. Ağa çıkılmaz."""

import os
import shutil
from datetime import date

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import vela.ui.watchlists as watchlists
import vela.web.app as web_app
from vela.data.store import store_path
from vela.web.app import create_app

INDEX = pd.bdate_range("2025-01-01", "2026-12-07", name="date")
calls: list[str] = []
failing: set[str] = {"SNDK"}


def source(ticker, start, end):
    calls.append(ticker)
    if ticker in failing:
        raise RuntimeError("kaynak cevap vermedi")
    close = np.linspace(100, 200, len(INDEX))
    if ticker == "ASELS.IS":
        close[-50] = 0.0
    return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1.0},
                        index=INDEX)


@pytest.fixture
def client(tmp_path, monkeypatch):
    calls.clear()
    failing.clear()
    failing.add("SNDK")
    monkeypatch.setattr(web_app, "today", lambda: date(2026, 12, 8))
    monkeypatch.setattr(watchlists, "load_watchlists",
                        lambda: {"Deneme": ["THYAO.IS", "ASELS.IS", "SNDK"], "Bos": []})
    app = TestClient(create_app(source=source, store_root=tmp_path / "depo", results_db=tmp_path / "s.sqlite"))
    app.store_root = tmp_path / "depo"
    return app


def test_without_refresh_nothing_is_downloaded(client):
    body = client.get("/api/data-health", params={"universe": "Deneme"}).json()
    assert calls == []
    assert body["universe"] == "Deneme" and body["as_of"] == "2026-12-08"
    assert [row["level"] for row in body["rows"]] == ["hata", "hata", "hata"]
    assert body["summary"]["hata"] == 3


def test_refresh_downloads_then_reports_problems(client):
    body = client.get("/api/data-health", params={"universe": "Deneme", "refresh": "true"}).json()
    rows = {row["symbol"]: row for row in body["rows"]}
    assert set(calls) == {"THYAO.IS", "ASELS.IS", "SNDK"}
    assert rows["THYAO.IS"]["level"] == "tamam" and rows["THYAO.IS"]["last_date"] == "2026-12-07"
    assert rows["THYAO.IS"]["name"] == "Türk Hava Yolları"
    assert rows["ASELS.IS"]["level"] == "hata"
    assert any(issue["kind"] == "sifir_negatif" for issue in rows["ASELS.IS"]["issues"])
    assert rows["SNDK"]["level"] == "hata" and "kaynak cevap vermedi" in rows["SNDK"]["issues"][0]["text"]
    assert body["summary"] == {"tamam": 1, "bilgi": 0, "uyari": 0, "hata": 2}


def test_stored_data_is_read_without_download(client):
    client.get("/api/data-health", params={"universe": "Deneme", "refresh": "true"})
    calls.clear()
    body = client.get("/api/data-health", params={"universe": "Deneme"}).json()
    assert calls == [] and body["summary"]["tamam"] == 1
    assert store_path("THYAO.IS", "1d", root=client.store_root).is_file()


def test_unknown_or_empty_list_is_400(client):
    assert client.get("/api/data-health", params={"universe": "Yok"}).status_code == 400
    assert client.get("/api/data-health", params={"universe": "Bos"}).status_code == 400



def _age(path, hours):
    old = path.stat().st_mtime - hours * 3600
    os.utime(path, (old, old))
    return path.stat().st_mtime


def test_refresh_updates_a_single_stale_symbol(client):
    """İnceleme bulgusu: ön indirme 2'den az eski sembolü atlar; listede tek eski sembol de güncellenmeli."""
    failing.clear()
    client.get("/api/data-health", params={"universe": "Deneme", "refresh": "true"})
    path = store_path("THYAO.IS", "1d", root=client.store_root)
    before = _age(path, 7)  # 6 saatten eski: yeniden indirilmeli; diğerleri taze
    client.get("/api/data-health", params={"universe": "Deneme", "refresh": "true"})
    assert path.stat().st_mtime > before


def test_failed_update_of_stored_symbol_shows_the_message(client):
    failing.clear()
    client.get("/api/data-health", params={"universe": "Deneme", "refresh": "true"})
    for symbol in ("THYAO.IS", "ASELS.IS"):
        _age(store_path(symbol, "1d", root=client.store_root), 7)
    failing.update({"THYAO.IS", "ASELS.IS"})
    shutil.rmtree(os.environ["VELA_CACHE_DIR"], ignore_errors=True)  # indirme önbelleği kaynağı atlatmasın
    rows = {row["symbol"]: row for row in
            client.get("/api/data-health", params={"universe": "Deneme", "refresh": "true"}).json()["rows"]}
    issue = next(issue for issue in rows["THYAO.IS"]["issues"] if issue["kind"] == "guncellenemedi")
    assert "kaynak cevap vermedi" in issue["text"] and rows["THYAO.IS"]["level"] == "uyari"
