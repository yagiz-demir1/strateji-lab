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


class Source:
    """[start, end) aralığını döner; `fail` sembollerinde hata verir; çağrıları kaydeder."""

    def __init__(self, data, fail=()):
        self.data, self.fail, self.calls = data, set(fail), []

    def __call__(self, symbol, start, end):
        self.calls.append((symbol, start))
        if symbol in self.fail:
            raise RuntimeError("HTTP 429")
        return self.data[(self.data.index >= start) & (self.data.index < end)]


TODAY = pd.Timestamp("2026-12-08")
YAHOO_FULL = bars("2000-01-03", "2026-12-08")
EODHD_FULL = YAHOO_FULL.copy()
EODHD_FULL[["open", "high", "low", "close"]] *= 0.99  # farklı temettü düzeltmesi


def stored(df, last="2026-12-01"):
    return df[df.index <= last][nightly.COLUMNS]


def test_yahoo_symbol_moves_to_eodhd_with_full_history_from_eodhd():
    primary, yahoo = Source(EODHD_FULL), Source(YAHOO_FULL)
    df, status, note, source = nightly.update_with_sources("AAA", stored(YAHOO_FULL), "yahoo", primary, yahoo, TODAY)
    assert (status, source) == ("yeniden", "eodhd") and "EODHD" in note
    assert primary.calls == [("AAA", nightly.START)] and yahoo.calls == []
    assert df["close"].iloc[0] == pytest.approx(99.0) and df.index.max() == TODAY


def test_eodhd_symbol_updates_only_from_eodhd():
    primary, yahoo = Source(EODHD_FULL), Source(YAHOO_FULL)
    df, status, _, source = nightly.update_with_sources("AAA", stored(EODHD_FULL), "eodhd", primary, yahoo, TODAY)
    assert (status, source) == ("guncel", "eodhd") and yahoo.calls == []
    assert len(primary.calls) == 1 and primary.calls[0][1] != nightly.START


def test_eodhd_failure_rebuilds_symbol_from_yahoo_without_mixing():
    primary, yahoo = Source(EODHD_FULL, fail={"AAA"}), Source(YAHOO_FULL)
    df, status, note, source = nightly.update_with_sources("AAA", stored(EODHD_FULL), "eodhd", primary, yahoo, TODAY)
    assert (status, source) == ("yeniden", "yahoo") and "429" in note
    assert yahoo.calls == [("AAA", nightly.START)]
    pd.testing.assert_frame_equal(df, YAHOO_FULL[nightly.COLUMNS], check_freq=False)


def test_short_eodhd_history_keeps_yahoo_and_is_not_retried():
    short = EODHD_FULL[EODHD_FULL.index >= "2015-01-01"]
    primary, yahoo = Source(short), Source(YAHOO_FULL)
    df, status, note, source = nightly.update_with_sources("AAA", stored(YAHOO_FULL), "yahoo", primary, yahoo, TODAY)
    assert (status, source) == ("guncel", "yahoo-kisa") and "kısa" in note
    assert df.index.min() == YAHOO_FULL.index.min() and df.index.max() == TODAY
    primary.calls.clear()
    _, status, _, source = nightly.update_with_sources("AAA", df, "yahoo-kisa", primary, yahoo, TODAY)
    assert source == "yahoo-kisa" and primary.calls == []


def test_nightly_run_stores_source_and_skips_eodhd_for_unmapped_symbols(tmp_path):
    data = bars("2026-01-01", "2026-12-08")
    primary, yahoo = Source(data), Source(data)
    summary = nightly.run(tmp_path, ["AAPL", "^GSPC"], fetch=yahoo, today=TODAY, workers=1, primary=primary,
                          supports=lambda s: eodhd.to_eodhd(s) is not None)
    assert summary["symbols"]["AAPL"]["source"] == "eodhd"
    assert summary["symbols"]["^GSPC"]["source"] == "yahoo"
    assert [c[0] for c in primary.calls] == ["AAPL"]
    assert "Kaynak: eodhd: 1, yahoo: 1" in nightly.report(summary)
    assert nightly.read_sources(tmp_path / nightly.PRICES_FILE) == {"AAPL": "eodhd", "^GSPC": "yahoo"}
    assert set(nightly.read_prices(tmp_path / nightly.PRICES_FILE)) == {"AAPL", "^GSPC"}
    # İkinci gece: AAPL saklanan kaynağından (EODHD) sadece son günleri ister
    primary.calls.clear()
    nightly.run(tmp_path, ["AAPL", "^GSPC"], fetch=yahoo, today=TODAY, workers=1, primary=primary,
                supports=lambda s: eodhd.to_eodhd(s) is not None)
    assert primary.calls and primary.calls[0][1] != nightly.START


def test_source_options():
    assert nightly.source_options("yahoo") == {}
    options = nightly.source_options("eodhd")
    assert options["primary"] is eodhd.fetch and not options["supports"]("^GSPC") and options["supports"]("AAPL")
    with pytest.raises(ValueError):
        nightly.source_options("stooq")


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

    rows = eodhd.compare_sources(["AAPL", "THYAO.IS", "^GSPC"], "2026-11-01", "2026-12-09",
                                 lambda s, *r: a if s == "AAPL" else broken(s, *r), lambda *_: a)
    text = eodhd.report(rows)
    assert "| AAPL | AAPL.US | uyumlu |" in text
    assert "| THYAO.IS | THYAO.IS | hata: HTTP 404 |" in text
    assert "| ^GSPC |  | eşleşme yok:" in text
    assert "Özet: eşleşme yok: 1, hata: 1, uyumlu: 1" in text


def test_compare_ignores_duplicate_days():
    a = bars("2026-11-02", "2026-12-08")
    b = pd.concat([a, a.iloc[[-1]]])
    row = eodhd.compare(a, b)
    assert row["common"] == len(a) and eodhd.verdict(row) == "uyumlu"


def test_exchanges_report_lists_found_and_missing_codes():
    def get(url):
        path = urlparse(url).path
        if path.endswith("exchanges-list/"):
            return json.dumps([{"Code": "IS", "Name": "Istanbul"}, {"Code": "US", "Name": "USA"}]).encode()
        assert path.endswith("exchange-symbol-list/IS")
        return json.dumps([{"Code": "THYAO", "Type": "Common Stock"}, {"Code": "XU100", "Type": "INDEX"}]).encode()

    text = eodhd.exchanges_report(["IS", "TSE"], token="x", get=get)
    assert "EODHD borsa sayısı: 2" in text
    assert "- IS (Istanbul): 2 sembol, 1 hisse; örnek: THYAO" in text
    assert "- TSE: listede yok" in text
