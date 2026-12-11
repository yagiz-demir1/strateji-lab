"""Sembol kontrolü: bilinen sorunlar listesi (30.11).

Bilinen ve süresi dolmamış sorun iş akışını kırmızı yapmaz; yeni sorun ve süresi dolmuş bilinen sorun yapar.
Sorunu kalmayan bilinen sembol özette "listeden çıkarılabilir" diye yazılır.
"""

from datetime import date

import sembol_kontrol as sk


def row(symbol, problem=False):
    text = "HATA 502: veri yok" if problem else "100 mum (2026-01-01 … 2026-11-27)"
    return {"symbol": symbol, "1d": text, "1w": "20 mum", "1mo": "5 mum"}


def test_known_issue_file_is_read(tmp_path):
    path = tmp_path / "bilinen.csv"
    path.write_text("sembol,son_tarih,neden\nSNDK,2026-12-31,Bölünmeden beri veri yok\n", encoding="utf-8")
    assert sk.load_known(path) == {"SNDK": (date(2026, 12, 31), "Bölünmeden beri veri yok")}
    assert sk.load_known(tmp_path / "yok.csv") == {}


def test_known_unexpired_issue_does_not_fail_but_new_and_expired_do():
    known = {"SNDK": (date(2026, 12, 31), "bölünme"), "OLD": (date(2026, 11, 1), "eski not")}
    rows = [row("AAPL"), row("SNDK", True), row("OLD", True), row("NEW", True)]
    result = sk.classify(rows, known, date(2026, 11, 30))
    assert [r["symbol"] for r in result["new"]] == ["NEW"]
    assert [r["symbol"] for r in result["known"]] == ["SNDK"]
    assert [r["symbol"] for r in result["expired"]] == ["OLD"]
    assert result["resolved"] == []
    assert result["failed"] is True


def test_only_known_issues_pass_and_resolved_ones_are_reported():
    known = {"SNDK": (date(2026, 12, 31), "bölünme"), "FIXED": (date(2026, 12, 31), "düzeldi")}
    rows = [row("AAPL"), row("SNDK", True), row("FIXED")]
    result = sk.classify(rows, known, date(2026, 11, 30))
    assert result["failed"] is False
    assert result["resolved"] == ["FIXED"]
    text = sk.summary(rows, result)
    assert "SNDK" in text and "bilinen" in text.lower()
    assert "FIXED" in text and "çıkarılabilir" in text


def test_repository_known_issues_file_is_valid():
    known = sk.load_known(sk.KNOWN_FILE)
    assert all(isinstance(until, date) and reason for until, reason in known.values())


def test_warm_asks_for_quotes_in_chunks_of_at_most_sixty():
    """08.12: semboller programdaki gibi toplu istenir (aynı anda indirme gerçek veriyle de sınansın)."""
    calls = []

    class Client:
        def get(self, path, params):
            calls.append((path, params["symbols"].split(",")))

    symbols = [f"S{i}" for i in range(130)]
    sk.warm(Client(), symbols)
    assert [path for path, _ in calls] == ["/api/quotes"] * 3
    assert [len(chunk) for _, chunk in calls] == [60, 60, 10]
    assert [s for _, chunk in calls for s in chunk] == symbols


def test_raw_close_check():
    import pandas as pd
    days = pd.to_datetime(["2020-08-28", "2020-08-31"])
    good = pd.DataFrame({"close": [124.0, 129.0], "raw_close": [499.0, 129.0]}, index=days)
    bad = good.assign(raw_close=[124.0, 129.0])  # bölünme geri alınmamış
    splits = {"AAPL": ("2020-08-28", 4.0)}
    assert sk.raw_close_problems(lambda s: good, splits) == []
    assert "AAPL" in sk.raw_close_problems(lambda s: bad, splits)[0]
    assert "okunamadı" in sk.raw_close_problems(lambda s: good.drop(columns="raw_close"), splits)[0]
