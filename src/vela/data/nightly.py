"""Gece veri hazırlama 1: sembol listesindeki her sembolün günlük fiyatı (08.12, Yağız isteği).

GitHub her iş günü gece çalıştırır; iş akışı ve veri gizli `yagiz-demir1/vela-veri` deposundadır (Yağız: veri gizli
kalsın; bu depo herkese açık ve Yahoo verisini açıkça dağıtmak kullanım şartlarıyla çelişebilir). Önceki gecenin
dosyası oradaki `gece-veri` sürüm ekinden indirilir, her sembol için sadece son günler Yahoo'dan alınıp eklenir,
sonuç yine oraya yüklenir.
Nedensellik testleri ("petrol düşerse THY ne yaptı") bütün sembollerin hazır ve aynı gün güncellenmiş fiyatına
dayanır; program tek tek indirmek zorunda kalmaz.

Çıktı klasöründe üç dosya:
- `fiyatlar.parquet`: uzun tablo (`symbol`, `date`, `open`, `high`, `low`, `close`, `volume`); temettü ve bölünme
  düzeltilmiş fiyatlar (programdaki `loader` ile aynı kaynak ve ayar). Temizlenmemiş: temizliği okuyan yapar.
- `ozet.json`: her sembolün durumu, satır sayısı, ilk ve son günü, eskiyip eskimediği ve veri kalitesi notları
  (`vela.data.quality.clean_prices`). Veri uyarı paneli ve iş akışı özeti bunu okur.
- `hizali.parquet`: her iş günü için o gün bilinen değerler (`vela.data.panel`, 2. parça).

Kurallar:
- Kaynak okunamaz ya da boş dönerse o sembolün eski satırları olduğu gibi kalır (durum "hata").
- Düzeltilmiş fiyatlar her temettü ve bölünmede geriye doğru değişir: son günlerle birlikte önceki
  `OVERLAP_DAYS` gün de indirilir; ortak günlerin kapanışı değişmişse sembolün bütün geçmişi yeniden indirilir.
  Saklanan son gün karşılaştırılmaz (vadeli işlemler gece de işlem görür; o gün kaynakta bitmemiş olabilir).
- Listeden çıkan sembol dosyadan da çıkar (endeksten çıkan hisseler listede kaldığı için bu sadece silinen satırdır).
- Kaynak (G-202, `update_with_sources`): `--kaynak eodhd` ile EODHD (lisanslı) ana kaynak, Yahoo yedek; varsayılan
  `yahoo`. Bir sembolün bütün geçmişi tek kaynaktandır (kaynaklar temettüyü farklı düzeltir; karışık geçmiş getirileri
  bozar). Kaynak `fiyatlar.parquet`'in `source` sütununda saklanır ve özete yazılır:
  - `eodhd` sembolde EODHD alınamazsa sembol Yahoo'dan baştan iner (yedek); sonraki gece EODHD'ye geri geçilir.
  - `yahoo` sembol her gece EODHD'den baştan indirilmeye çalışılır (geçiş); EODHD geçmişi saklanandan bir yıldan fazla
    kısaysa sembol `yahoo-kisa` olur ve bir daha denenmez (Yahoo'nun uzun geçmişi kaybolmasın).
  - EODHD karşılığı olmayan semboller (endeks, vadeli) hep Yahoo'dan gelir.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from vela.data.atomic import atomic_write_text, atomic_write_with
from vela.data.quality import clean_prices

COLUMNS = ["open", "high", "low", "close", "volume"]
START = "2000-01-01"
OVERLAP_DAYS = 10
ADJUST_TOLERANCE = 1e-4  # ortak günlerde kapanış farkı (oran) bundan büyükse geçmiş yeniden ölçeklenmiştir (%0,15'lik temettü de)
SHORT_HISTORY_DAYS = 365  # tam indirme saklanandan bu kadar geç başlıyorsa kısa dönmüştür; eski geçmiş korunur
STALE_DAYS = 7  # son günü bundan eski sembol "eski" sayılır (takvim günü; hafta sonu ve tatil sığar)
MAX_FAIL_SHARE = 0.10  # indirilemeyen sembol payı bunu aşarsa iş akışı kırmızı olur
WORKERS = 6  # programdaki toplu indirme ile aynı (`web/app.py` PREFETCH_WORKERS)
PRICES_FILE = "fiyatlar.parquet"
SUMMARY_FILE = "ozet.json"
RELEASE_TAG = "gece-veri"

Fetch = Callable[[str, str, str], pd.DataFrame]


def empty_prices() -> pd.DataFrame:
    return pd.DataFrame({col: pd.Series(dtype="float64") for col in COLUMNS}, index=pd.DatetimeIndex([]))


def _normalize(raw: pd.DataFrame | None) -> pd.DataFrame:
    """Kaynağın tablosunu küçük harfli OHLCV, float ve sıralı, tekrarsız tarih indeksine çevirir."""
    if raw is None or raw.empty:
        return empty_prices()
    df = raw.copy()
    df.columns = [str(col).lower() for col in df.columns]
    missing = [col for col in COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Veride gerekli sütunlar eksik: {missing}")
    df = df[COLUMNS].astype("float64")
    index = pd.to_datetime(df.index)
    if index.tz is not None:
        index = index.tz_localize(None)
    df.index = index.normalize()
    df.index.name = None
    df = df[~df["close"].isna()]
    return df[~df.index.duplicated(keep="last")].sort_index()


def _default_fetch(symbol: str, start: str, end: str) -> pd.DataFrame:
    from vela.data.loader import _fetch_yfinance

    return _fetch_yfinance(symbol, start, end)


def _rescaled(old: pd.DataFrame, fresh: pd.DataFrame) -> bool:
    """Saklanan son gün hariç ortak günlerde kapanış değişmiş mi? Ortak gün yoksa bilinemez: değişmiş sayılır
    (ör. 10 günden uzun işlem durdurmasından sonra bedelsiz bölünme)."""
    common = old.index[:-1].intersection(fresh.index)
    if common.empty:
        return True
    before = old.loc[common, "close"]
    after = fresh.loc[common, "close"]
    change = ((after - before).abs() / before.abs().where(before != 0)).fillna(0)
    return bool((change > ADJUST_TOLERANCE).any())


def update_symbol(symbol: str, old: pd.DataFrame, fetch: Fetch, today: pd.Timestamp) -> tuple[pd.DataFrame, str, str]:
    """(yeni tablo, durum, not). Durum: "yeni" (ilk indirme), "guncel" (son günler eklendi),
    "yeniden" (geçmiş değişmiş, baştan indirildi), "degismedi" (kaynakta yeni gün yok: işlem durmuş ya da
    kaynak gecikmiş; eskilik `stale` ile görünür), "hata" (eski tablo değişmeden döner)."""
    end = (pd.Timestamp(today).normalize() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")

    def full(status: str, note: str):
        try:
            fresh = _normalize(fetch(symbol, START, end))
        except Exception as error:  # kaynak hatası tek sembolü durdurur, geceyi değil
            return old, "hata", f"indirilemedi: {error}"
        if fresh.empty:
            return old, "hata", "kaynak boş döndü"
        if not old.empty and fresh.index.min() > old.index.min() + pd.Timedelta(days=SHORT_HISTORY_DAYS):
            return old, "hata", (f"tam indirme kısa döndü ({fresh.index.min():%Y-%m-%d} başlıyor, saklanan "
                                 f"{old.index.min():%Y-%m-%d}); eski geçmiş korundu")
        return fresh, status, note

    if old.empty:
        return full("yeni", "")
    since = (old.index.max() - pd.Timedelta(days=OVERLAP_DAYS)).strftime("%Y-%m-%d")
    try:
        fresh = _normalize(fetch(symbol, since, end))
    except Exception as error:
        return old, "hata", f"indirilemedi: {error}"
    if fresh.empty:
        return old, "degismedi", "kaynakta yeni gün yok"
    if _rescaled(old, fresh):
        return full("yeniden", "fiyat geçmişi değişmiş (temettü ya da bölünme); baştan yeniden indirildi")
    # Kaynağın verdiği günler yenisiyle değişir; vermediği saklı günler (aradaki ya da sondaki eksik) kalır.
    combined = pd.concat([old[~old.index.isin(fresh.index)], fresh]).sort_index()
    return combined, "guncel", ""


YAHOO, EODHD, YAHOO_SHORT = "yahoo", "eodhd", "yahoo-kisa"


def _full_is_short(fresh: pd.DataFrame, old: pd.DataFrame) -> bool:
    return not old.empty and fresh.index.min() > old.index.min() + pd.Timedelta(days=SHORT_HISTORY_DAYS)


def update_with_sources(symbol: str, old: pd.DataFrame, old_source: str, primary: Fetch, fallback: Fetch,
                        today: pd.Timestamp) -> tuple[pd.DataFrame, str, str, str]:
    """(yeni tablo, durum, not, kaynak): `update_symbol`'ü sembolün geçmişi tek kaynaktan kalacak şekilde çalıştırır
    (kurallar modül açıklamasında). `primary` EODHD, `fallback` Yahoo."""
    if old_source == EODHD:
        df, status, note = update_symbol(symbol, old, primary, today)
        if status != "hata":
            return df, status, note, EODHD
        df, status, backup_note = update_symbol(symbol, empty_prices(), fallback, today)
        if status == "hata":
            return old, "hata", f"{note}; Yahoo: {backup_note}", EODHD
        return df, "yeniden", f"EODHD alınamadı ({note}); Yahoo'dan baştan indirildi", YAHOO
    if old_source == YAHOO_SHORT:
        return (*update_symbol(symbol, old, fallback, today), YAHOO_SHORT)
    df, status, note = update_symbol(symbol, empty_prices(), primary, today)  # geçiş denemesi: tam EODHD geçmişi
    if status != "hata" and not _full_is_short(df, old):
        return df, ("yeni" if old.empty else "yeniden"), ("" if old.empty else "kaynak EODHD oldu"), EODHD
    reason = (f"EODHD geçmişi kısa ({df.index.min():%Y-%m-%d} başlıyor); Yahoo'da kalır" if status != "hata"
              else f"EODHD alınamadı ({note})")
    df, status, yahoo_note = update_symbol(symbol, old, fallback, today)
    source = YAHOO_SHORT if reason.startswith("EODHD geçmişi kısa") else YAHOO
    return df, status, "; ".join(n for n in (yahoo_note, reason) if n), source


def read_sources(path: str | Path) -> dict[str, str]:
    """`fiyatlar.parquet`'teki sembol → kaynak (sütun yoksa ya da dosya yoksa boş)."""
    path = Path(path)
    if not path.exists():
        return {}
    import pyarrow.parquet as pq

    if "source" not in pq.read_schema(path).names:
        return {}
    table = pd.read_parquet(path, columns=["symbol", "source"]).drop_duplicates("symbol", keep="last")
    return {str(k): str(v) for k, v in zip(table["symbol"], table["source"]) if isinstance(v, str) and v}


def read_prices(path: str | Path) -> dict[str, pd.DataFrame]:
    """`fiyatlar.parquet` → {sembol: OHLCV tablosu}; dosya yoksa boş sözlük."""
    path = Path(path)
    if not path.exists():
        return {}
    long = pd.read_parquet(path)
    result = {}
    for symbol, part in long.groupby("symbol", sort=True):
        df = part.set_index("date")[COLUMNS].astype("float64")
        df.index = pd.DatetimeIndex(df.index)
        df.index.name = None
        result[str(symbol)] = df.sort_index()
    return result


def write_prices(path: str | Path, prices: dict[str, pd.DataFrame], sources: dict[str, str] | None = None) -> None:
    """Sözlüğü uzun tablo olarak atomik yazar (yarım dosya kalmaz); `sources` verilirse `source` sütunu da yazılır."""
    parts = []
    for symbol in sorted(prices):
        df = prices[symbol]
        if df.empty:
            continue
        part = df[COLUMNS].copy()
        part.insert(0, "date", part.index)
        part.insert(0, "symbol", symbol)
        if sources is not None:
            part["source"] = sources.get(symbol, "")
        parts.append(part.reset_index(drop=True))
    long = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(
        {"symbol": pd.Series(dtype="object"), "date": pd.Series(dtype="datetime64[ns]"),
         **{col: pd.Series(dtype="float64") for col in COLUMNS},
         **({"source": pd.Series(dtype="object")} if sources is not None else {})})
    atomic_write_with(path, lambda temp: long.to_parquet(temp, index=False, compression="zstd"))


def _symbol_summary(df: pd.DataFrame, status: str, note: str, today: pd.Timestamp) -> dict:
    last = df.index.max() if not df.empty else None
    stale = last is None or (pd.Timestamp(today).normalize() - last).days > STALE_DAYS
    return {
        "status": status,
        "note": note,
        "rows": int(len(df)),
        "first": df.index.min().strftime("%Y-%m-%d") if last is not None else None,
        "last": last.strftime("%Y-%m-%d") if last is not None else None,
        "stale": bool(stale),
        "quality": clean_prices(df)[1] if not df.empty else [],
    }


def run(out_dir: str | Path, symbols: Iterable[str], fetch: Fetch | None = None,
        today: pd.Timestamp | None = None, workers: int = WORKERS, primary: Fetch | None = None,
        supports: Callable[[str], bool] = lambda symbol: True) -> dict:
    """Klasördeki fiyat dosyasını günceller, özeti yazar ve döndürür. `primary` verilirse (EODHD) `fetch` yedektir
    (`update_with_sources`); `supports(sembol)` yanlışsa sembol sadece `fetch`'ten gelir."""
    out_dir = Path(out_dir)
    fetch = fetch or _default_fetch
    today = pd.Timestamp(today if today is not None else pd.Timestamp.now(tz="UTC").tz_localize(None)).normalize()
    symbols = list(dict.fromkeys(symbols))
    if not symbols:  # sembol listesi okunamadı: saklanan dosyalara dokunulmaz
        return {"date": today.strftime("%Y-%m-%d"), "counts": {}, "failed": [], "stale": [], "symbols": {}}
    stored = read_prices(out_dir / PRICES_FILE)
    stored_sources = read_sources(out_dir / PRICES_FILE)

    def one(symbol: str):
        old = stored.get(symbol, empty_prices())
        if primary is not None and supports(symbol):
            return symbol, *update_with_sources(symbol, old, stored_sources.get(symbol, ""), primary, fetch, today)
        return symbol, *update_symbol(symbol, old, fetch, today), YAHOO

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(one, symbols))

    prices = {symbol: df for symbol, df, _, _, _ in results}
    sources = {symbol: source for symbol, _, _, _, source in results}
    write_prices(out_dir / PRICES_FILE, prices, sources)
    per_symbol = {symbol: {**_symbol_summary(df, status, note, today), "source": source}
                  for symbol, df, status, note, source in results}
    summary = {
        "date": today.strftime("%Y-%m-%d"),
        "counts": dict(Counter(info["status"] for info in per_symbol.values())),
        "failed": [s for s, info in per_symbol.items() if info["status"] == "hata"],
        "stale": [s for s, info in per_symbol.items() if info["stale"]],
        "symbols": per_symbol,
    }
    atomic_write_text(out_dir / SUMMARY_FILE, json.dumps(summary, ensure_ascii=False, indent=1), newline="")
    return summary


def exit_code(summary: dict) -> int:
    """0: tamam; 1: hiç sembol yok, hizalanmış tablo kurulamadı ya da eksik kuruldu (uyarı) ya da indirilemeyen sembol payı `MAX_FAIL_SHARE`'i
    aşıyor."""
    total = len(summary["symbols"])
    info = summary.get("panel", {})
    if total == 0 or info.get("error") or info.get("warning"):
        return 1
    return 1 if len(summary["failed"]) / total > MAX_FAIL_SHARE else 0


def report(summary: dict) -> str:
    """İş akışı özeti için kısa metin."""
    lines = [f"Gün: {summary['date']} · sembol: {len(summary['symbols'])} · "
             + ", ".join(f"{k}: {v}" for k, v in sorted(summary["counts"].items()))]
    rows = sum(info["rows"] for info in summary["symbols"].values())
    lines.append(f"Toplam satır: {rows}")
    used = Counter(info["source"] for info in summary["symbols"].values() if info.get("source"))
    if set(used) - {YAHOO}:
        lines.append("Kaynak: " + ", ".join(f"{k}: {v}" for k, v in sorted(used.items())))
    for title, key in (("İndirilemeyen", "failed"), ("Eski (son günü bir haftadan eski)", "stale")):
        names = summary[key]
        lines.append(f"{title} ({len(names)}): " + (", ".join(names[:40]) + (" …" if len(names) > 40 else "")
                                                     if names else "yok"))
    for symbol, info in summary["symbols"].items():
        if info["status"] in ("hata", "yeniden") and info["note"]:
            lines.append(f"- {symbol}: {info['note']}")
    noted = [s for s, info in summary["symbols"].items() if info["quality"]]
    lines.append(f"Kalite notu olan sembol: {len(noted)}")
    if "panel" in summary:
        info = summary["panel"]
        lines.append(f"Hizalanmış tablo: HATA {info['error']}" if info["error"] else
                     f"Hizalanmış tablo: {info['rows']} gün × {info['columns']} sütun ({info['events']} takvim olayı)")
        if info.get("warning"):
            lines.append(f"Hizalanmış tablo uyarısı: {info['warning']}")
    return "\n".join(lines)


def source_options(name: str) -> dict:
    """`--kaynak` → `run`'ın kaynak ayarları: `yahoo` → {}; `eodhd` → EODHD ana, Yahoo yedek."""
    if name == YAHOO:
        return {}
    if name == EODHD:
        from vela.data import eodhd

        return {"primary": eodhd.fetch, "supports": lambda symbol: eodhd.to_eodhd(symbol) is not None}
    raise ValueError(f"bilinmeyen kaynak: {name}")


def prepare(out_dir: str | Path, symbols: Iterable[str], *, fetch: Fetch | None = None,
            today: pd.Timestamp | None = None, calendar_path: str | Path | None = None,
            rates_dir=None, macro_dir=None, sources: dict | None = None) -> dict:
    """Bütün gece: fiyatları günceller (`run`), sonra hizalanmış tabloyu (`panel.PANEL_FILE`) yazar.

    Tablo kurulamazsa fiyat dosyası yine de yazılmış olur, eski tablo silinir (fiyatlarla uyuşmayan tablo kalmasın);
    özette `panel.error` hatayı söyler. Verilen takvim dosyası yoksa ya da bütün dış seriler boşsa (faiz ve makro
    klasörü bulunamadı) tablo yazılır ama `panel.warning` dolar; ikisi de iş akışını kırmızı yapar.
    """
    from vela.data import calendar, external, panel

    summary = run(out_dir, symbols, fetch=fetch, today=today, **(sources or {}))
    if not summary["symbols"]:
        return summary
    target = Path(out_dir) / panel.PANEL_FILE
    warnings = []
    try:
        rows = []
        if calendar_path is not None:
            if Path(calendar_path).is_file():
                rows = calendar.load(calendar_path)
            else:
                warnings.append(f"takvim dosyası yok ({calendar_path}); olay sütunu yok")
        prices = read_prices(Path(out_dir) / PRICES_FILE)
        table = panel.build(prices, calendar_rows=rows, rates_dir=rates_dir, macro_dir=macro_dir)
        names = [item["name"] for item in external.available()]
        if len(table) and table[names].isna().all().all():
            warnings.append("bütün faiz ve enflasyon sütunları boş (veri/faiz ve veri/makro bulunamadı mı?)")
        weekend = panel.weekend_closes(prices)
        if weekend:
            warnings.append(f"{weekend} hafta sonu tarihli kapanış tabloya girmedi")
        panel.write(table, target)
        summary["panel"] = {"rows": int(len(table)), "columns": int(len(table.columns)),
                            "events": int(sum(c.startswith("olay:") for c in table.columns)), "error": "",
                            "warning": "; ".join(warnings)}
    except Exception as error:  # tablo hatası fiyatları bekletmesin; iş akışı kırmızı olur
        target.unlink(missing_ok=True)
        summary["panel"] = {"rows": 0, "columns": 0, "events": 0, "error": f"{type(error).__name__}: {error}",
                            "warning": "; ".join(warnings)}
    atomic_write_text(Path(out_dir) / SUMMARY_FILE, json.dumps(summary, ensure_ascii=False, indent=1), newline="")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bütün sembollerin günlük fiyatlarını günceller (gece veri hazırlama).")
    parser.add_argument("--dir", default="gece", help="fiyatlar.parquet, hizali.parquet ve ozet.json klasörü")
    parser.add_argument("--takvim", default=None, help="ekonomik takvim (takvim.csv); yoksa tabloda olay sütunu olmaz")
    parser.add_argument("--faiz", default=None, help="politika faizi klasörü (varsayılan: depodaki veri/faiz)")
    parser.add_argument("--makro", default=None, help="enflasyon serileri klasörü (varsayılan: depodaki veri/makro)")
    parser.add_argument("--kaynak", choices=["yahoo", "eodhd"], default="yahoo",
                        help="fiyat kaynağı: eodhd = önce EODHD (EODHD_API_KEY), alınamazsa Yahoo")
    args = parser.parse_args(argv)
    from vela.data.symbols import load_symbols

    summary = prepare(args.dir, load_symbols()["symbol"].tolist(), sources=source_options(args.kaynak),
                      calendar_path=args.takvim,
                      rates_dir=args.faiz, macro_dir=args.makro)
    print(report(summary))
    return exit_code(summary)


if __name__ == "__main__":
    sys.exit(main())
