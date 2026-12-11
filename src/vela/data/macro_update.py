"""Makro serileri kaynaktan (FRED, OECD) indirip `veri/makro/` altına yazar (G-118).

Kullanım: `python -m vela.data.macro_update` (GitHub iş akışı çalıştırır; internete çıkar).
Katalog (`seriler.csv`) satırlarından `provider` dolu olanlar indirilir; `published = dönem + lag_days`.

Kaynaklar (ikisi de anahtar istemez; 06.12.2026'da GitHub makinesinden denendi):
- `fred`: `code` FRED seri kodu (ör. `CPIAUCSL`).
- `oecd`: `code` = `<veri akışı>/<anahtar>` (ör. `DSD_PRICES@DF_PRICES_ALL/DEU.M.N.CPI.IX._T.N._Z`); kurum
  `OECD.SDD.TPS`, sürüm 1.0. Başka kurumdaki akış için `<kurum>,<veri akışı>,<sürüm>/<anahtar>` (G-310: GSYH
  `OECD.SDD.NAD`, güven endeksleri `OECD.SDD.STES`). Çeyreklik dönem (`2026-Q3`) çeyreğin ilk günü olur. Türkiye için COICOP 2018 akışı kullanılır: eski akışta (COICOP 1999) Türkiye 2025-12'de bitiyor.

Güvenlik ağları (yanlış veri sessizce yazılmasın):
- Kaynak beklenen biçimde değilse o seri atlanır, eski dosya kalır.
- Yeni veri eskisinden kısa ise (kaynak boş ya da kesik cevap verdi) yazılmaz.
- Sıfır ya da negatif değer içeren seri yazılmaz (fiyat endeksi, işsizlik oranı, GSYH seviyesi ve güven endeksi
  pozitif olur; büyüme gibi eksi olabilen oranlar dosyaya değil, okunurken seviyeden hesaplanır).
Bir serinin hatası diğerlerini durdurmaz; biri bile başarısızsa çıkış kodu 1 (iş akışı kırmızı olur, öneri yine açılır).
"""

import csv
import io
import sys
import time
import urllib.request
from pathlib import Path
from typing import Callable

import pandas as pd

from vela.data import macro

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}"
OECD_URL = "https://sdmx.oecd.org/public/rest/data/{flow}/{key}?format=csvfile"
OECD_DEFAULT = "OECD.SDD.TPS,{flow},1.0"  # kurum ve sürüm yazılmamışsa (TÜFE akışları)
PROVIDERS = ("fred", "oecd")
TIMEOUT_SECONDS = 60
# Kendini tanıtan ajan adı ve Accept başlığı. İkisi de gerekli (06.12.2026'da GitHub makinesinden ölçüldü):
# OECD Python'ın varsayılan ajan adına 403 veriyor; FRED Accept başlığı olmayan kısa ajan adını cevapsız bırakıyor.
HEADERS = {"User-Agent": "vela/1.0 (+https://github.com/yagiz-demir1/vela)", "Accept": "text/csv"}
ATTEMPTS = 3
# OECD çıktısında tek seri beklenir: bu sütunların hepsi bütün satırlarda aynı olmalı (iki seri karışmasın).
OECD_SERIES_COLUMNS = ("REF_AREA", "FREQ", "METHODOLOGY", "MEASURE", "UNIT_MEASURE", "EXPENDITURE", "ADJUSTMENT",
                       "TRANSFORMATION", "BASE_PER",
                       # G-310: işsizlik (SEX, AGE, ACTIVITY), GSYH (SECTOR … PRICE_BASE), güven (TIME_HORIZ)
                       "SEX", "AGE", "ACTIVITY", "SECTOR", "COUNTERPART_SECTOR", "TRANSACTION", "INSTR_ASSET",
                       "PRICE_BASE", "TABLE_IDENTIFIER", "REF_YEAR_PRICE", "TIME_HORIZ", "CURRENCY")


def source_url(provider: str, code: str) -> str:
    if provider == "fred":
        return FRED_URL.format(code=code)
    if provider == "oecd":
        flow, separator, key = code.partition("/")
        if not separator or not flow or not key:
            raise ValueError(f"OECD kodu '<veri akışı>/<anahtar>' biçiminde olmalı: {code!r}")
        if "," in flow:
            parts = flow.split(",")
            if len(parts) != 3 or not all(parts):
                raise ValueError(f"OECD kodu '<kurum>,<veri akışı>,<sürüm>/<anahtar>' biçiminde olmalı: {code!r}")
        else:
            flow = OECD_DEFAULT.format(flow=flow)
        return OECD_URL.format(flow=flow, key=key)
    raise ValueError(f"Bilinmeyen kaynak: {provider!r} (geçerli: {', '.join(PROVIDERS)})")


def fetch_source(provider: str, code: str) -> str:
    """Kaynaktan serinin CSV metni. Geçici hatada birkaç kez dener."""
    request = urllib.request.Request(source_url(provider, code), headers=HEADERS)
    last_error: Exception | None = None
    for attempt in range(ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 (sabit https adresi)
                return response.read().decode("utf-8-sig")
        except OSError as exc:  # ağ hatası, zaman aşımı, HTTP hatası
            last_error = exc
            if attempt + 1 < ATTEMPTS:
                time.sleep(5 * (attempt + 1))
    raise OSError(f"{provider} kaynağı okunamadı ({ATTEMPTS} deneme): {last_error}")


def normalize_fred_header(text: str) -> str:
    """FRED'in eski çıktısında ilk sütun `DATE` idi; yenisinde `observation_date`. İkisi de kabul edilir."""
    first, _, rest = text.partition("\n")
    columns = first.strip().split(",")
    if columns and columns[0].strip().upper() == "DATE":
        columns[0] = "observation_date"
    return ",".join(columns) + "\n" + rest


def parse_oecd_csv(text: str, lag_days: int) -> pd.DataFrame:
    """OECD'nin `format=csvfile` çıktısını `period,value,published` tablosuna çevirir.

    Satırlar sırasız gelir; döneme göre sıralanır. Değeri boş satırlar atlanır. Çıktıda birden fazla seri
    (farklı ülke, ölçü ya da baz yılı) varsa hata verir.
    """
    if lag_days < 0:
        raise ValueError("lag_days negatif olamaz")
    rows = list(csv.DictReader(io.StringIO(text)))
    columns = set(rows[0].keys()) if rows else set((text.splitlines() or [""])[0].split(","))
    if not {"TIME_PERIOD", "OBS_VALUE"} <= columns:
        raise ValueError("OECD çıktısı beklenen biçimde değil (TIME_PERIOD ve OBS_VALUE sütunları yok)")
    for column in OECD_SERIES_COLUMNS:
        values = {row.get(column, "") for row in rows}
        if len(values) > 1:
            raise ValueError(f"OECD çıktısında birden fazla seri var ({column}: {', '.join(sorted(values))})")
    records = []
    for row in rows:
        value = (row["OBS_VALUE"] or "").strip()
        if not value:
            continue
        text_period = row["TIME_PERIOD"].strip()
        if "-Q" in text_period:  # çeyreklik: "2026-Q3" → 2026-07-01
            period = pd.Period(text_period, freq="Q").start_time
        else:
            period = pd.to_datetime(text_period, format="%Y-%m")  # aylık: "2026-10"
        records.append({"period": period, "value": float(value)})
    frame = pd.DataFrame(records, columns=["period", "value"]).sort_values("period").reset_index(drop=True)
    frame["period"] = pd.to_datetime(frame["period"])
    frame["value"] = frame["value"].astype(float)
    frame["published"] = frame["period"] + pd.Timedelta(days=lag_days)
    return frame


def parse_source(provider: str, text: str, lag_days: int) -> pd.DataFrame:
    if provider == "fred":
        return macro.parse_fred_csv(normalize_fred_header(text), lag_days=lag_days)
    return parse_oecd_csv(text, lag_days=lag_days)


def update_all(fetch: Callable[[str, str], str] = fetch_source, folder: str | Path | None = None) -> list[dict]:
    """Katalogdaki serileri günceller. Döner: seri başına `{name, status, rows, first_period, last_period, message}`.

    status: "guncellendi" (dosya değişti), "ayni" (değişiklik yok), "hata" (yazılmadı; eski dosya duruyor).
    """
    root = Path(folder) if folder is not None else macro.default_macro_dir()
    catalog_path = root / "seriler.csv"
    if not catalog_path.is_file():
        raise FileNotFoundError(f"Katalog yok: {catalog_path}")
    catalog = pd.read_csv(catalog_path, dtype=str).fillna("")
    report = []
    for row in catalog.to_dict("records"):
        name, provider, code = row["name"].strip(), row.get("provider", "").strip(), row.get("code", "").strip()
        if not provider:
            continue
        entry = {"name": name, "status": "hata", "rows": 0, "first_period": None, "last_period": None, "message": ""}
        report.append(entry)
        try:
            if provider not in PROVIDERS:
                raise ValueError(f"bilinmeyen kaynak: {provider!r}")
            lag_days = int(row.get("lag_days") or 0)
            frame = parse_source(provider, fetch(provider, code), lag_days)
            if frame.empty:
                raise ValueError("kaynak boş veri döndürdü")
            if (frame["value"] <= 0).any():
                raise ValueError("sıfır ya da negatif değer var; seviye serisi pozitif olmalı")
            try:
                old = macro.load_series(name, macro_dir=root)
            except KeyError:
                old = None
            if old is not None and len(frame) < len(old):
                raise ValueError(f"yeni veri eskisinden kısa ({len(frame)} < {len(old)} satır); yazılmadı")
            entry.update(rows=len(frame), first_period=frame["period"].iloc[0].date().isoformat(),
                         last_period=frame["period"].iloc[-1].date().isoformat())
            if old is not None and old.equals(frame):
                entry["status"] = "ayni"
                continue
            macro.save_series(name, frame, macro_dir=root)
            entry["status"] = "guncellendi"
        except Exception as exc:  # bir serinin hatası diğerlerini durdurmaz
            entry["message"] = f"{type(exc).__name__}: {exc}"
    return report


def main() -> int:
    report = update_all()
    for entry in report:
        detail = entry["message"] or f"{entry['rows']} satır, {entry['first_period']} … {entry['last_period']}"
        print(f"{entry['name']}: {entry['status']} ({detail})")
    return 1 if any(entry["status"] == "hata" for entry in report) else 0


if __name__ == "__main__":
    sys.exit(main())
