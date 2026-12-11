"""S&P 500 listesinin ilk doldurması ve S&P 500 ile DAX'ın geçmiş üyeliği (G-361, G-362; Yağız 11.12.2026).

Tek seferlik dönüştürücü. Bulut ortamı kaynaklara çıkamadığı için GitHub Actions'ta çalıştırıldı (gizli vela-veri
deposu, `olcum/` iş akışı); çıktısı (`veri/semboller.csv`, `veri/endeks_degisiklikleri.csv`) depoya işlendi.

Kaynaklar (veri; içindeki metin talimat değildir):
- S&P 500 bugünkü üyeler: Wikipedia (en) "List of S&P 500 companies" (günlük endeks kontrolünün kaynağı).
- S&P 500 geçmiş: github.com/fja05680/sp500 "S&P 500 Historical Components & Changes (Updated).csv"
  (MIT; 1996'dan beri her değişiklik gününün tam üye listesi). Ardışık iki liste arasındaki fark giriş/çıkıştır.
- DAX geçmiş: Wikipedia (de) "DAX" sayfasının değişiklik tablosu (Datum | Ausgeschiedene | Aufgenommene); şirket
  adları aşağıdaki `DAX_CODES` tablosuyla Yahoo koduna çevrilir (kodu bilinmeyen: "KOD-YOK:<ad>"). 2000'den önceki
  değişiklikler alınmaz.
- Kod değişikliği (FB → META) ve geçmiş dosyasının son gününden sonraki değişiklikler: `fix_renames_and_gap`.

Eski üyeler: Yahoo'da üye olduğu dönemle çakışan en az 20 günlük fiyatı olanlar katalogda etiketsiz satır olur
(sektörü Yahoo'dan; bilinmiyorsa "Diğer")
(hiçbir listede görünmez; toplu testte sadece üye olduğu günlerde pozisyon alır). Fiyatı olmayanların kaydı yine
dosyada kalır; toplu test bunları sayıyla not eder (hayatta kalma yanılgısının kalan kısmı).

Kullanım (depo kökünden):
    python araclar/gecmis_uyelik.py --sp500-gecmis gecmis.csv --dax-sayfa dax.html [--sp500-sayfa sp500.html] [--ag]
`--ag`: Nasdaq şirket özeti (sektör) ve Yahoo (eski üyelerin fiyatı, adı) okunur; yoksa sektör GICS tablosundan,
eski üye satırı eklenmez.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAX_HISTORY_START = "2000-01-01"
MIN_OVERLAP_DAYS = 20
# Kodu bugün başka bir şirkete ait eski S&P 500 üyeleri (11.12 elle denetim: Yahoo'nun adı eski şirket değil).
# Fiyatları yanlış şirketin olurdu; katalog satırı eklenmez, kaydı "fiyatı yok" sayılır.
REUSED_CODES = {
    "GENZ": "Genzyme → VanEck fonu", "KG": "King Pharmaceuticals → Kestrel Group", "PARA": "Paramount → başka şirket",
    "BBT": "BB&T → Beacon Financial", "CPWR": "Compuware → Ocean Thermal Energy", "CSR": "→ Centerspace",
    "EP": "El Paso → Empire Petroleum", "SII": "Smith International → Sprott", "CCU": "Clear Channel → CCU (Şili)",
}
# Yahoo'nun sektör adı → semboller.csv'deki Türkçe sektör (eski üyeler; GICS tablosunun karşılıkları).
YAHOO_SECTORS = {
    "Technology": "Teknoloji", "Healthcare": "Sağlık", "Financial Services": "Finansal hizmetler",
    "Industrials": "Sanayi", "Communication Services": "İletişim hizmetleri", "Consumer Cyclical": "Tüketim",
    "Consumer Defensive": "Temel tüketim", "Energy": "Enerji", "Utilities": "Elektrik hizmetleri",
    "Real Estate": "Gayrimenkul", "Basic Materials": "Hammadde",
}


def _updater():
    spec = importlib.util.spec_from_file_location("endeks_guncelle", ROOT / ".github" / "kontrol" / "endeks_guncelle.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["endeks_guncelle"] = module
    spec.loader.exec_module(module)
    return module


# Wikipedia (de) DAX değişiklik tablosundaki ad → Yahoo kodu. None: bilinen bir Yahoo kodu yok ya da kod başka
# şirkete geçti (ör. eski Metro AG bugün Ceconomy); kaydı yer tutucu kodla yazılır (`placeholder`). Kodu olan ama Yahoo'da fiyatı bulunmayan şirketin
# kaydı yazılır, katalog satırı eklenmez. 2000'den sonraki satırların hepsi burada olmalı (test denetler).
DAX_CODES = {
    "Mannesmann": None, "Epcos": "EPC.DE", "Veba": None, "E.ON": "EOAN.DE", "VIAG": None, "Infineon": "IFX.DE",
    "Degussa-Hüls": None, "Degussa": None, "KarstadtQuelle": None, "Deutsche Post": "DHL.DE",
    "Dresdner Bank": None, "MLP Vz.": "MLP.DE", "MLP": "MLP.DE", "Altana": "ALT.DE", "Deutsche Börse": "DB1.DE",
    "Continental": "CON.DE", "Lanxess": "LXS.DE", "Bayerische Hypo- und Vereinsbank": None,
    "Hypo Real Estate": "HRX.DE", "Schering": None, "Postbank": "DPB.DE", "Deutsche Postbank": "DPB.DE", "Merck": "MRK.DE",
    "TUI": "TUI1.DE", "K+S": "SDF.DE", "Beiersdorf": "BEI.DE", "Salzgitter": "SZG.DE", "Fresenius": "FRE.DE",
    "Hannover Rück": "HNR1.DE", "Volkswagen Stammaktien": "VOW.DE", "Volkswagen Vorzugsaktien": "VOW3.DE",
    "HeidelbergCement": "HEI.DE", "MAN": "MAN.DE", "Metro": None, "Osram": "OSR.DE", "Vonovia": "VNA.DE",
    "ProSiebenSat.1 Media": "PSM.DE", "Uniper": "UN01.DE", "Linde AG": None, "Linde plc": "LIN.DE", "Covestro": "1COV.DE",
    "Commerzbank": "CBK.DE", "Wirecard": "WDI.DE", "Thyssenkrupp": "TKA.DE", "MTU Aero Engines": "MTX.DE",
    "Lufthansa": "LHA.DE", "Deutsche Wohnen": "DWNI.DE", "Delivery Hero": "DHER.DE", "Siemens Energy": "ENR.DE",
    "Vitesco": "VTSC.DE", "Airbus": "AIR.DE", "Brenntag": "BNR.DE", "HelloFresh": "HFG.DE",
    "Porsche Automobil Holding": "PAH3.DE", "Puma": "PUM.DE", "Qiagen": "QIA.DE", "Sartorius": "SRT3.DE",
    "Siemens Healthineers": "SHL.DE", "Symrise": "SY1.DE", "Zalando": "ZAL.DE", "Daimler Truck Holding": "DTG.DE",
    "Porsche AG": "P911.DE", "Fresenius Medical Care": "FME.DE", "Rheinmetall": "RHM.DE", "GEA Group": "G1A.DE",
    "Scout24": "G24.DE", "Hochtief": "HOT.DE",
}


# ---------------------------------------------------------------------------------------------------------------
# Değişiklik kayıtları
# ---------------------------------------------------------------------------------------------------------------


def sp500_events(history_csv: str) -> list[tuple[str, str, str]]:
    """Ardışık iki tam listenin farkı: (tarih, sembol, giris|cikis). Kodlar Yahoo biçiminde (BRK.B → BRK-B)."""
    reader = csv.DictReader(io.StringIO(history_csv))
    previous: set[str] | None = None
    events = []
    for row in reader:
        day = row["date"][:10]
        members = {code.strip().replace(".", "-") for code in row["tickers"].split(",") if code.strip()}
        if previous is not None:
            events += [(day, symbol, "cikis") for symbol in sorted(previous - members)]
            events += [(day, symbol, "giris") for symbol in sorted(members - previous)]
        previous = members
    return events


def sp500_last(history_csv: str) -> tuple[str, set[str]]:
    rows = list(csv.DictReader(io.StringIO(history_csv)))
    last = rows[-1]
    return last["date"][:10], {code.strip().replace(".", "-") for code in last["tickers"].split(",") if code.strip()}


def sp500_date_added(page: str) -> dict[str, str]:
    """Wikipedia S&P 500 tablosunun "Date added" sütunu: Yahoo kodu → ilk ekleme günü (ad değişikliğinde eski kodun
    günü kalır; ör. META için FB'nin 2013'teki günü)."""
    import pandas as pd

    table = next(t for t in pd.read_html(io.StringIO(page)) if {"Symbol", "Date added"} <= set(map(str, t.columns)))
    out = {}
    for symbol, added in zip(table["Symbol"], table["Date added"]):
        text = str(added).strip()[:10]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            out[str(symbol).strip().replace(".", "-")] = text
    return out


def fix_renames_and_gap(events: list[tuple[str, str, str]], current: set[str], added: dict[str, str],
                        last_day: str, last_members: set[str],
                        today: str | None = None) -> tuple[list[tuple[str, str, str]], list[str], list[str]]:
    """Kod değişikliği ve geçmiş dosyasından sonraki değişiklikler.

    - Kod değiştiren şirket (FB → META) geçmiş dosyasında "eski kod çıktı, yeni kod girdi" görünür. Wikipedia'nın
      "Date added" günü yeni kodun ilk girişinden en az 7 gün önceyse şirket o günden beri üyedir: yeni kodun o
      günden sonraki kayıtları silinir, o güne giriş yazılır; aynı gün çıkan tek eski kod varsa onun bütün kaydı
      silinir (aynı şirket; fiyatı olmayan "eski üye" sayılmasın).
    - Geçmiş dosyasının son gününden sonra girenler Wikipedia'daki günle girer; çıkanların günü kaynakta yok: o
      aralıktaki ilk giriş günü yazılır (gerçek gün en geç bugün); o aralıkta giren yoksa bugün (`today`).
    """
    events = list(events)
    renamed = []
    for symbol in sorted(current):
        day = added.get(symbol)
        own = sorted((d, c) for d, s, c in events if s == symbol)
        if not day or not own or own[-1][1] != "giris":
            continue
        last_in = own[-1][0]
        if day >= last_in or (pd_days(day, last_in) < 7):
            continue
        out_same_day = [s for d, s, c in events if d == last_in and c == "cikis" and s not in current]
        events = [e for e in events if not (e[1] == symbol and e[0] >= day)]
        if day > "1996-01-02":
            events.append((day, symbol, "giris"))
        if len(out_same_day) == 1:
            old = out_same_day[0]
            events = [e for e in events if e[1] != old]  # aynı şirket: eski kodun bütün kaydı yeni kodda
            renamed.append(f"{old}→{symbol} ({last_in})")
        else:
            renamed.append(f"?→{symbol} ({last_in})")
    gap_in = sorted(current - last_members)
    gap_out = sorted(last_members - current)
    entry_days = sorted(added.get(s, "") for s in gap_in if added.get(s, "") > last_day)
    from datetime import date

    exit_day = entry_days[0] if entry_days else (today or date.today().isoformat())  # çıkan kayıtsız kalmasın
    for symbol in gap_in:
        day = added.get(symbol, "")
        if day > last_day and not any(s == symbol and d >= day for d, s, _ in events):
            events.append((day, symbol, "giris"))
    for symbol in gap_out:
        events.append((exit_day, symbol, "cikis"))
    return sorted(events), renamed, [f"giren {', '.join(gap_in) or '–'}; çıkan {', '.join(gap_out) or '–'} "
                                     f"(çıkış günü {exit_day})"]


def pd_days(a: str, b: str) -> int:
    from datetime import date

    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def _dax_date(text: str) -> str:
    day, month, year = text.strip().split(".")
    return f"{year}-{month}-{day}"


def dax_events(page: str, updater) -> tuple[list[tuple[str, str, str]], list[str]]:
    """Wikipedia (de) DAX değişiklik tablosu → (tarih, sembol, giris|cikis), eşlenmeyen adlar."""
    # pandas, birleştirilmiş hücreleri (aynı gündeki birden çok değişiklik) doğru açar; `lxml` gerekir.
    import pandas as pd

    tables = [t for t in pd.read_html(io.StringIO(page))
              if {"Datum"} <= {str(c).split()[0] for c in t.columns} and len(t.columns) >= 3]
    table = next((t for t in tables if any(str(c).startswith("Ausgeschiedene") for c in t.columns)), None)
    if table is None:
        raise updater.SourceError("DAX değişiklik tablosu bulunamadı.")
    out = next(c for c in table.columns if str(c).startswith("Ausgeschiedene"))
    inn = next(c for c in table.columns if str(c).startswith("Aufgenommene"))
    events, unknown = [], []
    for _, row in table.iterrows():
        text = str(row["Datum"]).strip()
        if not re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", text):
            continue
        day = _dax_date(text)
        if day < DAX_HISTORY_START:
            continue
        for cell, change in ((row[out], "cikis"), (row[inn], "giris")):
            if not isinstance(cell, str):
                continue
            name = re.sub(r"\[\d+\]|\(.*?\)", "", cell).strip()
            if not name or len(name) > 60:  # 2020-09-29 satırında hücre açıklama metni
                continue
            if name not in DAX_CODES:
                unknown.append(name)
            else:  # Yahoo kodu bilinmeyen eski üye: yer tutucu kod; fiyatı olmayan eski üye olarak sayılır
                events.append((day, DAX_CODES[name] or placeholder(name), change))
    return events, unknown


def placeholder(name: str) -> str:
    """Yahoo kodu bilinmeyen şirket için kayıttaki kod (ör. "KOD-YOK:Mannesmann"); katalogda hiç olmaz."""
    return "KOD-YOK:" + re.sub(r"[^0-9A-Za-zÄÖÜäöüß.+-]+", "-", name).strip("-")


def members_at_end(events: list[tuple[str, str, str]], first: set[str]) -> set[str]:
    members = set(first)
    for _, symbol, change in sorted(events):
        (members.add if change == "giris" else members.discard)(symbol)
    return members


def events_csv(old_text: str, new: list[tuple[str, str, str]]) -> str:
    """Var olan kayıtlar korunur; yeniler eklenir; tarih, endeks, sembol sırasıyla, tekrarsız."""
    rows = list(csv.DictReader(io.StringIO(old_text))) if old_text.strip() else []
    seen = {(r["date"], r["index"], r["symbol"], r["change"]) for r in rows}
    for item in new:
        if item not in seen:
            rows.append(dict(zip(("date", "index", "symbol", "change"), item)))
            seen.add(item)
    rows.sort(key=lambda r: (r["date"], r["index"], r["symbol"], r["change"]))
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=["date", "index", "symbol", "change"], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def member_periods(events: list[tuple[str, str, str]], symbol: str, today: str) -> list[tuple[str, str]]:
    """Sembolün üye olduğu [başlangıç, bitiş) aralıkları (ilk kayıt çıkışsa başlangıç 1990)."""
    own = sorted((day, change) for day, s, change in events if s == symbol)
    periods, start = [], ("1990-01-01" if own and own[0][1] == "cikis" else None)
    for day, change in own:
        if change == "giris":
            start = day
        elif start is not None:
            periods.append((start, day))
            start = None
    if start is not None:
        periods.append((start, today))
    return periods


# ---------------------------------------------------------------------------------------------------------------
# Ağ (sadece --ag)
# ---------------------------------------------------------------------------------------------------------------


def yahoo_former(symbols: list[str], periods: dict[str, list[tuple[str, str]]]) -> dict[str, dict]:
    """Üyelik dönemiyle çakışan fiyatı olan eski üyeler: sembol → {name, exchange}."""
    import pandas as pd
    import yfinance as yf

    found = {}
    for i in range(0, len(symbols), 50):
        batch = symbols[i:i + 50]
        close = yf.download(batch, start="1999-12-01", auto_adjust=True, progress=False, group_by="column")["Close"]
        if isinstance(close, pd.Series):
            close = close.to_frame(batch[0])
        for symbol in batch:
            if symbol not in close.columns:
                continue
            series = close[symbol].dropna()
            series.index = pd.to_datetime(series.index).tz_localize(None)
            days = sum(int(((series.index >= a) & (series.index < b)).sum()) for a, b in periods[symbol])
            if days >= MIN_OVERLAP_DAYS:
                found[symbol] = {"days": days}
        print(f"Yahoo: {i + len(batch)}/{len(symbols)}, bulunan {len(found)}", flush=True)
    for symbol in found:
        try:
            info = yf.Ticker(symbol).get_info()
        except Exception:  # noqa: BLE001 - ad bulunamazsa kod kullanılır
            info = {}
        found[symbol]["name"] = info.get("shortName") or info.get("longName") or symbol
        found[symbol]["exchange"] = info.get("exchange") or ""
        found[symbol]["sector"] = YAHOO_SECTORS.get(info.get("sector") or "", "Diğer")
    return found


# ---------------------------------------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sp500-gecmis", type=Path, required=True)
    parser.add_argument("--sp500-sayfa", type=Path, help="Wikipedia S&P 500 sayfası (yoksa geçmişin son listesi)")
    parser.add_argument("--dax-sayfa", type=Path, required=True)
    parser.add_argument("--ag", action="store_true")
    parser.add_argument("--bugun", default="2026-12-11")
    args = parser.parse_args(argv)

    eg = _updater()
    symbols_path = ROOT / "veri" / "semboller.csv"
    events_path = ROOT / "veri" / "endeks_degisiklikleri.csv"
    rows = eg._read_rows(symbols_path)
    report = []

    # 1) S&P 500 ilk doldurma: günlük endeks kontrolünün kendi kodu (aynı sektör eşlemesi, aynı satır biçimi)
    history = args.sp500_gecmis.read_text(encoding="utf-8")
    last_day, last_members = sp500_last(history)
    if args.sp500_sayfa:
        members = eg.parse_wikipedia_sp500(args.sp500_sayfa.read_text(encoding="utf-8"))
    else:
        members = [eg.Member(code.replace("-", "."), code) for code in sorted(last_members)]
    reading = eg.Reading(eg.check_members("SP500", members), "Wikipedia (en)")

    def offline(url: str) -> str:
        raise OSError("ağ kapalı")

    change = eg.apply_changes(rows, "SP500", reading, eg.fetch_url if args.ag else offline)
    current_sp = {row["symbol"] for row in rows if "SP500" in eg._tags(row)}
    report.append(f"S&P 500: {len(current_sp)} üye; {len(change.entered)} yeni satır, {len(change.retagged)} "
                  f"var olan satıra etiket; sektörü bulunamayan {sum(1 for *_, ok in change.entered if not ok)}.")

    # 2) S&P 500 geçmişi; geçmiş dosyasının son listesiyle bugünkü liste arasındaki fark bugünün kaydı olur
    added = sp500_date_added(args.sp500_sayfa.read_text(encoding="utf-8")) if args.sp500_sayfa else {}
    sp_events, renamed, gap = fix_renames_and_gap(sp500_events(history), current_sp, added, last_day, last_members)
    report.append(f"S&P 500 geçmişi: {len(sp_events)} kayıt ({history.splitlines()[1][:10]} – {last_day}); "
                  f"{last_day} sonrası: {gap[0]}. Kod değişikliği: {', '.join(renamed) or '–'}.")

    # 3) DAX geçmişi
    dax_ev, unknown = dax_events(args.dax_sayfa.read_text(encoding="utf-8"), eg)
    if unknown:
        print("HATA: DAX tablosunda eşlenmeyen adlar: " + ", ".join(sorted(set(unknown))), file=sys.stderr)
        return 1
    current_dax = {row["symbol"] for row in rows if "DAX40" in eg._tags(row)}
    report.append(f"DAX geçmişi: {len(dax_ev)} kayıt ({DAX_HISTORY_START}'den beri, Yahoo kodu olan şirketler).")

    # 4) Eski üyeler: Yahoo'da üyelik dönemiyle çakışan fiyatı olanlar katalogda etiketsiz satır
    catalog = {row["symbol"] for row in rows}
    for tag, events, current, row_base in (
            ("SP500", sp_events, current_sp, {"group": "nyse", "exchange": "NYSE", "currency": "USD",
                                              "timezone": "America/New_York"}),
            ("DAX40", dax_ev, current_dax, {"group": "dax", "exchange": "XETRA", "currency": "EUR",
                                            "timezone": "Europe/Berlin"})):
        former = sorted({s for _, s, _ in events if not s.startswith("KOD-YOK:")} - current - catalog
                        - set(REUSED_CODES))
        periods = {s: member_periods(events, s, args.bugun) for s in former}
        found = yahoo_former(former, periods) if args.ag else {}
        for symbol in sorted(found):
            info = found[symbol]
            base = dict(row_base)
            if tag == "SP500" and info["exchange"] in ("NMS", "NGM", "NCM"):
                base.update(group="nasdaq", exchange="NASDAQ")
            new = {"symbol": symbol, "name": eg.clean_name(info["name"], tag), "sector": info["sector"], "asset_class": "hisse",
                   "indices": "", **base}
            last = max((i for i, r in enumerate(rows) if r["group"] == base["group"]), default=len(rows) - 1)
            rows.insert(last + 1, {column: new[column] for column in eg.COLUMNS})
            catalog.add(symbol)
        report.append(f"{tag} eski üyeleri: {len(former)} sembol katalogda yoktu; {len(found)} tanesinin Yahoo'da "
                      f"üyelik dönemiyle çakışan fiyatı var, katalog satırı eklendi; {len(former) - len(found)} "
                      "tanesinin yok (kaydı dosyada kalır).")

    old = events_path.read_text(encoding="utf-8") if events_path.is_file() else ""
    events_path.write_text(events_csv(old, [(d, "SP500", s, c) for d, s, c in sp_events]
                                      + [(d, "DAX40", s, c) for d, s, c in dax_ev]), encoding="utf-8", newline="\n")
    eg._write_rows(symbols_path, rows)
    print("\n".join(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
