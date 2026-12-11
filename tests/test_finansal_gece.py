"""Gece BIST mali tabloları (G-373): sabırlı istek, sıra, süre sınırı, eski kaydın korunması."""

import json
from datetime import datetime

import pandas as pd
import pytest

from vela.data import finansal_gece as gece
from vela.data import fundamentals_pit as pit

NOW = datetime(2026, 12, 11, 23, 0)


def fake_source(calls, fail=()):
    def source(symbol, first):
        calls.append((symbol, first))
        if symbol in fail:
            raise TimeoutError("cevap yok")
        column = pd.Timestamp("2025-12-31")
        income = pd.DataFrame({column: [10.0, 100.0]}, index=["Net Income", "Total Revenue"])
        return {"income_annual": income, "source": "İş Yatırım"}, []
    return source


def test_patient_fetch_retries_then_answers(monkeypatch):
    tries, waits = [], []

    class Answer:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"ok": true, "value": []}'

    def urlopen(request, timeout):
        tries.append(timeout)
        if len(tries) < 3:
            raise TimeoutError("yavaş")
        return Answer()

    monkeypatch.setattr(gece.urllib.request, "urlopen", urlopen)
    assert gece.patient_fetch({"companyCode": "THYAO"}, wait=waits.append) == {"ok": True, "value": []}
    assert tries == [gece.TIMEOUT] * 3 and waits == [5, 10]
    tries.clear()
    with pytest.raises(TimeoutError):
        gece.patient_fetch({"companyCode": "THYAO"}, tries=2, wait=waits.append)


def test_source_asks_long_history_first_then_recent_years():
    asked = []

    def fetch(params):
        asked.append(params["year1"])
        return {"ok": True, "value": []}
    source = gece.isyatirim_source(fetch)
    with pytest.raises(LookupError):
        source("THYAO.IS", True)
    assert min(asked) <= 2026 - gece.LONG_YEARS + 1


def test_run_writes_records_and_skips_fresh_symbols(tmp_path):
    path, calls = tmp_path / gece.FILE, []
    summary = gece.run(path, ["THYAO.IS", "ASELS.IS"], source=fake_source(calls), now=NOW)
    assert summary["done"] == ["THYAO.IS", "ASELS.IS"] or sorted(summary["done"]) == ["ASELS.IS", "THYAO.IS"]
    assert all(first for _, first in calls)  # ilk sefer uzun geçmiş
    data = gece.read(path)
    record = data["symbols"]["THYAO.IS"]["records"][0]
    assert record["available"] == "2026-03-22" and record["values"]["net_income"] == 10.0  # yasal son gün
    calls.clear()
    again = gece.run(path, ["THYAO.IS", "ASELS.IS"], source=fake_source(calls), now=NOW)
    assert calls == [] and again["skipped"] == 2


def test_failed_symbol_keeps_old_record_and_others_continue(tmp_path):
    path, calls = tmp_path / gece.FILE, []
    gece.run(path, ["THYAO.IS"], source=fake_source(calls), now=NOW)
    later = datetime(2026, 12, 25)
    summary = gece.run(path, ["THYAO.IS", "BIMAS.IS"], source=fake_source(calls, fail={"THYAO.IS"}), now=later)
    assert [s for s, _ in summary["failed"]] == ["THYAO.IS"] and summary["done"] == ["BIMAS.IS"]
    assert gece.read(path)["symbols"]["THYAO.IS"]["records"]  # eski kayıt duruyor
    assert gece.exit_code(summary) == 0
    assert gece.exit_code({"failed": [("A", "x")], "done": []}) == 1


def test_time_limit_stops_and_new_symbols_go_first(tmp_path):
    path, calls = tmp_path / gece.FILE, []
    gece.run(path, ["THYAO.IS"], source=fake_source(calls), now=NOW)
    ticks = iter([0, 0, 10_000])  # başlangıç, 1. sembol, 2. sembolde süre dolmuş
    calls.clear()
    summary = gece.run(path, ["THYAO.IS", "ASELS.IS", "BIMAS.IS"], source=fake_source(calls),
                       now=datetime(2026, 12, 25), minutes=1, clock=lambda: next(ticks))
    assert calls[0][0] in {"ASELS.IS", "BIMAS.IS"} and calls[0][1]  # kaydı olmayan önce, uzun geçmişle
    assert len(summary["done"]) == 1 and len(summary["left"]) == 2


def test_symbol_removed_from_list_leaves_file_and_only_bist_stocks_are_taken(tmp_path):
    path, calls = tmp_path / gece.FILE, []
    gece.run(path, ["THYAO.IS", "ASELS.IS"], source=fake_source(calls), now=NOW)
    gece.run(path, ["THYAO.IS"], source=fake_source(calls), now=NOW)
    assert list(gece.read(path)["symbols"]) == ["THYAO.IS"]
    table = pd.DataFrame({"symbol": ["THYAO.IS", "XU100.IS", "AAPL"], "asset_class": ["hisse", "endeks", "hisse"]})
    assert gece.bist_stocks(table) == ["THYAO.IS"]


def test_broken_file_reads_as_empty(tmp_path):
    (tmp_path / gece.FILE).write_text("{bozuk", encoding="utf-8")
    assert gece.read(tmp_path / gece.FILE) == {"updated": None, "symbols": {}}
    assert json.loads(json.dumps(gece.read(tmp_path / "yok.json")))["symbols"] == {}
    assert pit.ROWS_VERSION >= 2
