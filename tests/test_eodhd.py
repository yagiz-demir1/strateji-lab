"""EODHD fiyat kaynağı (G-202): sembol çevirisi, düzeltme hesabı, yedeğe düşme, iki kaynağın karşılaştırması."""

import json
import urllib.error
from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest

from vela.data import eodhd, nightly


@pytest.mark.parametrize("yahoo, expected", [
    ("THYAO.IS", "THYAO.IS"), ("7203.T", "7203.TSE"), ("BP.L", "BP.LSE"), ("SAP.DE", "SAP.XETRA"),
    ("AAPL", "AAPL.US"), ("BRK-B", "BRK-B.US"), ("USDTRY=X", "USDTRY.FOREX"), ("JPY=X", "USDJPY.FOREX"),
    ("^GSPC", None), ("GC=F", None), ("DX-Y.NYB", None), ("XYZ.PA", None), ("", None),
])
def test_to_eodhd(yahoo, expected):
    assert eodhd.to_eodhd(yahoo) == expected


ROWS = [
    {"date": "2026-12-08", "open": 20.0, "high": 22.0, "low": 19.0, "close": 21.0, "adjusted_close": 10.5,
     "volume": 1000},
    {"date": "2026-12-07", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "adjusted_close": 10.0,
     "volume": 500},
]


def test_from_eodhd_adjusts_ohlc_by_adjusted_close_ratio_and_keeps_raw_close():
    df = eodhd.from_eodhd(ROWS)
    assert list(df.index) == [pd.Timestamp("2026-12-07"), pd.Timestamp("2026-12-08")]
    day = df.loc["2026-12-08"]
    assert (day["open"], day["high"], day["low"], day["close"]) == (10.0, 11.0, 9.5, 10.5)
    assert day["raw_close"] == 21.0 and day["volume"] == 1000.0
    assert eodhd.from_eodhd([]).empty


def test_fetch_builds_request_with_inclusive_end_and_never_leaks_token():
    urls = []

    def get(url):
        urls.append(url)
        return json.dumps(ROWS).encode()

    df = eodhd.fetch("7203.T", "2026-12-01", "2026-12-09", token="GIZLI", get=get)
    assert len(df) == 2
    parsed = urlparse(urls[0])
    assert parsed.path == "/api/eod/7203.TSE"
    query = parse_qs(parsed.query)
    assert query["from"] == ["2026-12-01"] and query["to"] == ["2026-12-08"] and query["fmt"] == ["json"]

    def fail(url):
        raise urllib.error.HTTPError(url, 401, "Unauthenticated", {}, None)

    with pytest.raises(RuntimeError) as error:
        eodhd.fetch("AAPL", "2026-12-01", "2026-12-09", token="GIZLI", get=fail)
    assert "GIZLI" not in str(error.value) and "401" in str(error.value)


def test_fetch_without_key_or_mapping_raises_lookup_error(monkeypatch):
    monkeypatch.delenv(eodhd.KEY_ENV, raising=False)
    with pytest.raises(LookupError):
        eodhd.fetch("AAPL", "2026-12-01", "2026-12-09", get=lambda url: b"[]")
    with pytest.raises(LookupError):
        eodhd.fetch("^GSPC", "2026-12-01", "2026-12-09", token="x", get=lambda url: b"[]")


def bars(start, end, close=100.0):
    index = pd.bdate_range(start, end)
    closes = [close + i for i in range(len(index))]
    return pd.DataFrame({"open": closes, "high": closes, "low": closes, "close": closes,
                         "volume": [1.0] * len(index), "raw_close": closes}, index=index)


def test_fallback_uses_yahoo_when_eodhd_fails_or_is_empty_and_records_source():
    data = bars("2026-12-01", "2026-12-08")

    def primary(symbol, start, end):
        if symbol == "BOZUK":
            raise RuntimeError("HTTP 404")
        return pd.DataFrame() if symbol == "BOS" else data

    yahoo_calls = []

    def yahoo(symbol, start, end):
        yahoo_calls.append(symbol)
        return data

    fetch = eodhd.Fallback(primary, yahoo)
    for symbol in ("IYI", "BOZUK", "BOS"):
        assert len(fetch(symbol, "2026-12-01", "2026-12-09")) == len(data)
    assert yahoo_calls == ["BOZUK", "BOS"]
    assert fetch.sources == {"IYI": "eodhd", "BOZUK": "yahoo", "BOS": "yahoo"}
    assert "404" in fetch.notes["BOZUK"] and "IYI" not in fetch.notes


def test_nightly_run_writes_source_per_symbol(tmp_path):
    data = bars("2026-01-01", "2026-12-08")

    def primary(symbol, start, end):
        if symbol == "YAH":
            raise LookupError("YAH: EODHD karşılığı yok")
        return data[(data.index >= start) & (data.index < end)]

    def yahoo(symbol, start, end):
        return data[(data.index >= start) & (data.index < end)]

    summary = nightly.run(tmp_path, ["EOD", "YAH"], fetch=eodhd.Fallback(primary, yahoo),
                          today=pd.Timestamp("2026-12-08"), workers=1)
    assert summary["symbols"]["EOD"]["source"] == "eodhd"
    assert summary["symbols"]["YAH"]["source"] == "yahoo"
    assert "karşılığı yok" in summary["symbols"]["YAH"]["source_note"]
    assert "Kaynak: eodhd: 1, yahoo: 1" in nightly.report(summary)
    saved = json.loads((tmp_path / nightly.SUMMARY_FILE).read_text(encoding="utf-8"))
    assert saved["symbols"]["EOD"]["source"] == "eodhd"


def test_switching_source_rebuilds_history_from_the_new_source():
    """Saklanan geçmiş Yahoo'dan, EODHD temettüyü farklı düzeltmiş: karışık geçmiş kalmaz, baştan EODHD'den iner."""
    yahoo_data = bars("2026-01-01", "2026-12-01")
    eodhd_data = bars("2026-01-01", "2026-12-08")
    eodhd_data[["open", "high", "low", "close"]] *= 0.99

    def primary(symbol, start, end):
        return eodhd_data[(eodhd_data.index >= start) & (eodhd_data.index < end)]

    fetch = eodhd.Fallback(primary, lambda *a: pytest.fail("Yahoo'ya gerek yok"))
    df, status, _ = nightly.update_symbol("AAA", yahoo_data[nightly.COLUMNS], fetch, pd.Timestamp("2026-12-08"))
    assert status == "yeniden"
    assert df.index.min() == eodhd_data.index.min() and df["close"].iloc[0] == pytest.approx(99.0)


def test_source_fetch_names():
    assert nightly.source_fetch("yahoo") is nightly._default_fetch
    assert isinstance(nightly.source_fetch("eodhd"), eodhd.Fallback)
    with pytest.raises(ValueError):
        nightly.source_fetch("stooq")


def test_compare_flags_wrong_symbol_and_accepts_different_dividend_adjustment():
    a = bars("2026-11-02", "2026-12-08")
    same = a.copy()
    same[["open", "high", "low", "close"]] *= 0.97  # farklı temettü düzeltmesi: düzey farklı, getiri aynı
    row = eodhd.compare(a, same)
    assert row["price_bad"] == 0 and row["return_bad"] == 0 and eodhd.verdict(row) == "uyumlu"
    assert row["common"] == len(a) and row["first_a"] == "2026-11-02"

    other = a.copy()
    other["raw_close"] *= 1.5  # başka şirket ya da para birimi (ör. pens / sterlin)
    other["close"] = other["close"].iloc[::-1].to_numpy()
    row = eodhd.compare(a, other)
    assert row["price_bad"] == len(a) and eodhd.verdict(row) == "farkli"

    assert eodhd.verdict(eodhd.compare(a, a.iloc[0:0])) == "veri yok"


def test_compare_sources_report_lists_every_symbol_with_errors():
    a = bars("2026-11-02", "2026-12-08")

    def broken(symbol, start, end):
        raise RuntimeError("HTTP 404")

    rows = eodhd.compare_sources(["AAPL", "THYAO.IS"], "2026-11-01", "2026-12-09",
                                 lambda s, *r: a if s == "AAPL" else broken(s, *r), lambda *_: a)
    text = eodhd.report(rows)
    assert "| AAPL | AAPL.US | uyumlu |" in text
    assert "| THYAO.IS | THYAO.IS | hata: HTTP 404 |" in text
    assert "Özet: hata: 1, uyumlu: 1" in text
