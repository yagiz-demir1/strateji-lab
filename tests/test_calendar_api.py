"""Ekonomik takvim API'si (07.12; Haberler → Ekonomik takvim): GitHub'dan indirme, önbellek, internet yokken davranış."""

import os
import time

from fastapi.testclient import TestClient

from vela.data import calendar
from vela.web import calendar_api
from vela.web.app import create_app

CSV = calendar.to_csv([
    calendar.make_row("tcmb_faiz", "2026-10-22", time_utc="11:00", actual="36", previous="37"),
    calendar.make_row("fed_faiz", "2026-12-09", time_utc="19:00", previous="3.875"),
])


def make_client(tmp_path, fetch):
    return TestClient(create_app(store_root=tmp_path / "depo", results_db=tmp_path / "s.sqlite", calendar_fetch=fetch))


def test_calendar_is_downloaded_once_and_served(tmp_path):
    calls = []

    def fetch():
        calls.append(1)
        return CSV

    client = make_client(tmp_path, fetch)
    body = client.get("/api/calendar").json()
    assert body["warning"] is None and body["updated"]
    assert [row["id"] for row in body["rows"]] == ["tcmb_faiz:2026-10-22", "fed_faiz:2026-12-09"]
    assert body["countries"]["TR"] == "Türkiye" and body["categories"]["faiz"] == "Faiz kararı"
    assert {event["code"] for event in body["events"]} == set(calendar.EVENTS)
    client.get("/api/calendar")
    assert len(calls) == 1  # dosya taze: yeniden indirilmez
    client.get("/api/calendar?refresh=true")
    assert len(calls) == 2


def test_offline_shows_last_file_with_warning(tmp_path):
    client = make_client(tmp_path, lambda: CSV)
    client.get("/api/calendar")
    path = calendar_api.calendar_path()
    old = time.time() - (calendar_api.STALE_HOURS + 1) * 3600
    os.utime(path, (old, old))

    def offline():
        raise OSError("internet yok")

    client = make_client(tmp_path, offline)
    body = client.get("/api/calendar").json()
    assert "internet yok" in body["warning"] and len(body["rows"]) == 2


def test_wrong_download_is_not_written(tmp_path):
    client = make_client(tmp_path, lambda: "<html>404: Not Found</html>")
    body = client.get("/api/calendar").json()
    assert body["rows"] == [] and "eksik sütun" in body["warning"]
    assert not calendar_api.calendar_path().exists()
