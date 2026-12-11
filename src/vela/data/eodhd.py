"""EODHD fiyat kaynağı (G-202, 11.12, Yağız onayı): gece veri hazırlamada lisanslı ana kaynak, Yahoo yedek.

Neden: Yahoo'nun resmi API'si ve kullanım lisansı yok; EODHD'nin kişisel planı (Historian, bütün dünya günlük fiyat)
lisanslıdır. Topluluğa açılınca ayrıca ticari lisans gerekir (`KARARLAR.md` 2026-12-11).

- `to_eodhd`: Yahoo sembolü → EODHD sembolü. Endeks (`^`), vadeli (`=F`) ve `.NYB` EODHD'de farklı adlarla ya da
  hiç yok: `None` döner, bunlar Yahoo'dan gelir.
- `from_eodhd`: EODHD'nin OHLC'si ham (düzeltilmemiş), `adjusted_close` bölünme ve temettü düzeltilmiş. Düzeltilmiş
  OHLC = OHLC × (adjusted_close / close); Yahoo tarafındaki `loader.from_yahoo` ile aynı hesap. `raw_close` = close.
- Gece veride hangi sembolün hangi kaynaktan geleceği `nightly.update_with_sources`'ta (geçmiş tek kaynaktan kalır).
- `compare`: iki kaynağın aynı günlerdeki ham kapanış ve günlük getiri farkları (sembol eşleşmesi kontrolü).

Anahtar sadece `EODHD_API_KEY` ortam değişkeninden okunur; koda ve dosyaya yazılmaz, hata mesajlarında gösterilmez.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable

import pandas as pd

API = "https://eodhd.com/api/eod/"
KEY_ENV = "EODHD_API_KEY"
TIMEOUT = 30
# Yahoo soneki → EODHD borsa kodu (https://eodhd.com/financial-apis/list-supported-exchanges).
SUFFIXES = {"IS": "IS", "T": "TSE", "L": "LSE", "DE": "XETRA"}
PRICE_TOLERANCE = 0.005  # ham kapanış farkı (oran) bundan büyükse o gün "farklı" sayılır
RETURN_TOLERANCE = 0.005  # günlük getiri farkı (puan) bundan büyükse o gün "farklı" sayılır

Get = Callable[[str], bytes]
Fetch = Callable[[str, str, str], pd.DataFrame]


def to_eodhd(symbol: str) -> str | None:
    """`THYAO.IS` → `THYAO.IS`, `7203.T` → `7203.TSE`, `AAPL` → `AAPL.US`, `USDTRY=X` → `USDTRY.FOREX`,
    `JPY=X` → `USDJPY.FOREX`; EODHD'de karşılığı belirsiz olanlar (`^GSPC`, `GC=F`, `DX-Y.NYB`) → None."""
    symbol = symbol.strip().upper()
    if not symbol or symbol.startswith("^"):
        return None
    if symbol.endswith("=X"):
        pair = symbol[:-2]
        if len(pair) == 3:  # Yahoo'da "JPY=X" USD/JPY demek
            pair = "USD" + pair
        return f"{pair}.FOREX" if len(pair) == 6 else None
    if "=" in symbol:
        return None
    if "." in symbol:
        base, suffix = symbol.rsplit(".", 1)
        return f"{base}.{SUFFIXES[suffix]}" if suffix in SUFFIXES else None
    return f"{symbol}.US"


def _call(path: str, params: dict, token: str | None, get: Get | None):
    token = token or os.environ.get(KEY_ENV, "")
    if not token:
        raise LookupError(f"{KEY_ENV} tanımlı değil")
    query = urllib.parse.urlencode({"api_token": token, "fmt": "json", **params})
    try:
        body = (get or _http_get)(f"https://eodhd.com/api/{path}?{query}")
    except urllib.error.HTTPError as error:  # mesajda adres (ve anahtar) olmasın
        raise RuntimeError(f"EODHD {path}: HTTP {error.code}") from None
    except urllib.error.URLError as error:
        raise RuntimeError(f"EODHD {path}: bağlantı hatası ({error.reason})") from None
    return json.loads(body or b"[]")


def exchanges_report(codes: Iterable[str], *, token: str | None = None, get: Get | None = None) -> str:
    """EODHD'nin borsa listesinde aranan kodlar var mı, varsa kaç sembol var (1 + kod başına 1 istek)."""
    listed = {str(row.get("Code")): row for row in _call("exchanges-list/", {}, token, get)}
    lines = [f"EODHD borsa sayısı: {len(listed)}",
             "Kodlar: " + ", ".join(f"{code} ({row.get('Country')})" for code, row in sorted(listed.items()))]
    for code in codes:
        if code not in listed:
            lines.append(f"- {code}: listede yok")
            continue
        symbols = _call(f"exchange-symbol-list/{urllib.parse.quote(code)}", {}, token, get)
        stocks = [row for row in symbols if str(row.get("Type", "")).lower() == "common stock"]
        sample = ", ".join(str(row.get("Code")) for row in stocks[:8])
        lines.append(f"- {code} ({listed[code].get('Name')}): {len(symbols)} sembol, {len(stocks)} hisse; örnek: {sample}")
    return "\n".join(lines)


def from_eodhd(rows: list[dict]) -> pd.DataFrame:
    """EODHD JSON satırları → düzeltilmiş OHLCV + `raw_close` (tarih sıralı)."""
    columns = ["open", "high", "low", "close", "volume", "raw_close"]
    if not rows:
        return pd.DataFrame(columns=columns, dtype="float64")
    raw = pd.DataFrame(rows)
    raw.index = pd.to_datetime(raw["date"])
    raw = raw.sort_index()
    close = raw["close"].astype("float64")
    adjusted = raw["adjusted_close"].astype("float64") if "adjusted_close" in raw else close
    ratio = (adjusted / close.where(close != 0)).fillna(1.0)
    out = pd.DataFrame({
        "open": raw["open"].astype("float64") * ratio,
        "high": raw["high"].astype("float64") * ratio,
        "low": raw["low"].astype("float64") * ratio,
        "close": adjusted,
        "volume": raw["volume"].astype("float64"),
        "raw_close": close,
    }, index=raw.index)
    out.index.name = None
    return out


def _http_get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "vela-gece-veri"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return response.read()


def fetch(symbol: str, start: str, end: str, *, token: str | None = None, get: Get | None = None) -> pd.DataFrame:
    """Yahoo sembolü için [start, end) aralığının günlük fiyatı (`nightly.Fetch` imzası; end hariç).

    Karşılığı olmayan sembol ya da anahtar yoksa `LookupError`. HTTP hatası anahtarı göstermeden yükselir.
    """
    code = to_eodhd(symbol)
    if code is None:
        raise LookupError(f"{symbol}: EODHD karşılığı yok")
    token = token or os.environ.get(KEY_ENV, "")
    if not token:
        raise LookupError(f"{KEY_ENV} tanımlı değil")
    last = (pd.Timestamp(end) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    query = urllib.parse.urlencode({"api_token": token, "fmt": "json", "period": "d", "from": start, "to": last})
    try:
        body = (get or _http_get)(f"{API}{urllib.parse.quote(code)}?{query}")
    except urllib.error.HTTPError as error:  # mesajda adres (ve anahtar) olmasın
        raise RuntimeError(f"EODHD {code}: HTTP {error.code}") from None
    except urllib.error.URLError as error:
        raise RuntimeError(f"EODHD {code}: bağlantı hatası ({error.reason})") from None
    rows = json.loads(body or b"[]")
    if not isinstance(rows, list):
        raise RuntimeError(f"EODHD {code}: beklenmeyen cevap")
    return from_eodhd(rows)


def compare(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    """İki kaynağın aynı sembol için farkları. Ham kapanış (sembol ve para birimi doğru mu) ve düzeltilmiş kapanışın
    günlük getirisi (temettü düzeltme yöntemi farklı olsa da aynı olmalı) ortak günlerde karşılaştırılır."""
    a = a[~pd.DatetimeIndex(a.index).duplicated(keep="last")].sort_index()  # yfinance bazen son günü tekrarlar
    b = b[~pd.DatetimeIndex(b.index).duplicated(keep="last")].sort_index()
    a_days, b_days = pd.DatetimeIndex(a.index), pd.DatetimeIndex(b.index)
    common = a_days.intersection(b_days).sort_values()
    result = {"common": int(len(common)), "only_a": int(len(a_days.difference(b_days))),
              "only_b": int(len(b_days.difference(a_days))), "price_max": None, "price_bad": 0,
              "return_max": None, "return_bad": 0, "last": None,
              "first_a": a_days.min().strftime("%Y-%m-%d") if len(a_days) else None,
              "first_b": b_days.min().strftime("%Y-%m-%d") if len(b_days) else None}
    if common.empty:
        return result
    if "raw_close" in a and "raw_close" in b:
        ra, rb = a.loc[common, "raw_close"].astype(float), b.loc[common, "raw_close"].astype(float)
        diff = ((ra - rb).abs() / rb.abs().where(rb != 0)).dropna()
        if len(diff):
            result["price_max"] = round(float(diff.max()), 6)
            result["price_bad"] = int((diff > PRICE_TOLERANCE).sum())
    ca, cb = a.loc[common, "close"].astype(float), b.loc[common, "close"].astype(float)
    gap = (ca.pct_change() - cb.pct_change()).abs().dropna()
    if len(gap):
        result["return_max"] = round(float(gap.max()), 6)
        result["return_bad"] = int((gap > RETURN_TOLERANCE).sum())
    result["last"] = common.max().strftime("%Y-%m-%d")
    return result


def verdict(row: dict) -> str:
    """Karşılaştırma satırı → "uyumlu" / "farkli" / "veri yok"."""
    if not row["common"]:
        return "veri yok"
    if row["price_bad"] or row["return_bad"] > max(1, row["common"] // 100):
        return "farkli"
    return "uyumlu"


def compare_sources(symbols: Iterable[str], start: str, end: str, eodhd: Fetch, yahoo: Fetch) -> list[dict]:
    """Her sembol için iki kaynaktan [start, end) indirir ve `compare` + `verdict` satırı döner."""
    rows = []
    for symbol in symbols:
        row = {"symbol": symbol, "eodhd": to_eodhd(symbol)}
        if row["eodhd"] is None:  # endeks, vadeli: gece veride de Yahoo'dan gelir
            row.update({"eodhd": "", "verdict": "eşleşme yok", "note": "EODHD karşılığı yok; Yahoo'da kalır"})
            rows.append(row)
            continue
        try:
            left = eodhd(symbol, start, end)
            right = yahoo(symbol, start, end)
        except Exception as error:
            row.update({"verdict": "hata", "note": str(error)})
            rows.append(row)
            continue
        row.update(compare(left, right))
        row["verdict"] = verdict(row)
        rows.append(row)
    return rows


def report(rows: list[dict]) -> str:
    """Karşılaştırma tablosu (Markdown; iş akışı özetine yazılır)."""
    lines = ["| Sembol | EODHD | Sonuç | Ortak gün | Sadece EODHD | Sadece Yahoo | En büyük fiyat farkı | Farklı getiri günü "
             "| İlk gün EODHD / Yahoo |",
             "|---|---|---|---|---|---|---|---|---|"]
    for row in rows:
        if row["verdict"] in ("hata", "eşleşme yok"):
            lines.append(f"| {row['symbol']} | {row['eodhd']} | {row['verdict']}: {row['note']} | | | | | | |")
            continue
        price = "" if row["price_max"] is None else f"%{row['price_max'] * 100:.2f}"
        lines.append(f"| {row['symbol']} | {row['eodhd']} | {row['verdict']} | {row['common']} | {row['only_a']} | "
                     f"{row['only_b']} | {price} | {row['return_bad']} | {row['first_a']} / {row['first_b']} |")
    counts = pd.Series([row["verdict"] for row in rows]).value_counts().to_dict() if rows else {}
    lines.append("")
    lines.append("Özet: " + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="EODHD ile Yahoo fiyatlarını aynı günlerde karşılaştırır.")
    parser.add_argument("semboller", nargs="*", help="Yahoo sembolleri (ör. THYAO.IS AAPL 7203.T)")
    parser.add_argument("--gun", type=int, default=120,
                        help="kaç takvim günü geriye (ücretsiz plan 1 yıl verir; ilk günü görmek için büyük ver)")
    parser.add_argument("--json", default=None, help="sonuç satırlarının yazılacağı dosya")
    parser.add_argument("--borsa", nargs="*", default=None,
                        help="sadece borsa kontrolü: kodlar EODHD listesinde var mı (ör. IS TSE XTKS LSE)")
    args = parser.parse_args(argv)
    if args.borsa is not None:
        print(exchanges_report(args.borsa))
        return 0
    from vela.data.loader import _fetch_yfinance

    today = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    start = (today - pd.Timedelta(days=args.gun)).strftime("%Y-%m-%d")
    end = (today + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    rows = compare_sources(args.semboller, start, end, fetch, _fetch_yfinance)
    print(report(rows))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump(rows, handle, ensure_ascii=False, indent=1)
    checked = [row for row in rows if row["verdict"] != "eşleşme yok"]
    return 0 if checked and all(row["verdict"] == "uyumlu" for row in checked) else 1


if __name__ == "__main__":
    sys.exit(main())
