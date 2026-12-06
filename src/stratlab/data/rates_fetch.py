"""Faiz dosyalarının kendiliğinden güncellenmesi (G-128): politika faizleri FRED ve BIS'ten.

Kaynaklar (06.12.2026'da GitHub makinesinden denendi; anahtar gerekmez):
- EUR: FRED `ECBDFR`, ECB mevduat imkânı faizi (günlük).
- USD: FRED `DFEDTARU` ve `DFEDTARL`, Fed hedef aralığı; dosyaya orta nokta yazılır (aralık 25 baz puan).
- TRY: BIS `WS_CBPOL` `D.TR`, TCMB politika faizi (20 Mayıs 2010'dan beri bir hafta repo).

Dosyadaki satırlar değişmez; sadece dosyanın son tarihinden sonraki faiz değişiklikleri eklenir
(`rates_update.merge_rates`). Kaynak dosyanın son gününde başka bir değer veriyorsa uyarı yazılır (kaynaklar elle
girilen geçmişle uyuşmuyor demektir; öneriyi inceleyen bakar). Bir paranın hatası diğerlerini durdurmaz.

Kullanım: `python -m stratlab.data.rates_fetch` (iş akışı: `.github/workflows/makro-veri.yml`).
"""

import io
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path
from typing import Callable

import pandas as pd

from stratlab.data.macro_update import HEADERS
from stratlab.data.rates import default_rates_dir
from stratlab.data.rates_update import change_points, merge_rates, midpoint

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}"
BIS_URL = "https://stats.bis.org/api/v1/data/WS_CBPOL/D.{area}?format=csv&startPeriod={start}&detail=dataonly"
TIMEOUT_SECONDS = 60
ATTEMPTS = 3
STALE_DAYS = 45  # kaynağın son günü bundan eskiyse seri güncel değil sayılır (yazılmaz)
LOW, HIGH = -2.0, 150.0  # akıl kontrolü: politika faizi (yüzde) bu aralıkta olmalı
SOURCES = {  # para birimi → kaynak açıklaması (özette ve README'de)
    "EUR": "FRED ECBDFR",
    "USD": "FRED DFEDTARU/DFEDTARL orta noktası",
    "TRY": "BIS WS_CBPOL D.TR",
}


def fetch_text(url: str) -> str:
    """Adresin metni; geçici hatada birkaç kez dener."""
    request = urllib.request.Request(url, headers=HEADERS)
    last_error: Exception | None = None
    for attempt in range(ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 (sabit https adresi)
                return response.read().decode("utf-8-sig")
        except OSError as exc:
            last_error = exc
            if attempt + 1 < ATTEMPTS:
                time.sleep(5 * (attempt + 1))
    raise OSError(f"okunamadı ({ATTEMPTS} deneme): {url}: {last_error}")


def parse_fred(text: str) -> pd.Series:
    """FRED grafik CSV'si (ilk sütun tarih, ikinci sütun değer; eksik değer "." ya da boş) → günlük seri."""
    frame = pd.read_csv(io.StringIO(text), dtype=str)
    if frame.shape[1] < 2:
        raise ValueError("FRED çıktısında iki sütun yok")
    values = pd.to_numeric(frame.iloc[:, 1], errors="coerce")
    return pd.Series(values.to_numpy(), index=pd.to_datetime(frame.iloc[:, 0]), dtype=float).dropna()


def parse_bis(text: str) -> pd.Series:
    """BIS `detail=dataonly` CSV'si (`TIME_PERIOD`, `OBS_VALUE`; hafta sonları "NaN") → günlük seri."""
    frame = pd.read_csv(io.StringIO(text), dtype=str)
    if "TIME_PERIOD" not in frame or "OBS_VALUE" not in frame:
        raise ValueError("BIS çıktısında TIME_PERIOD ya da OBS_VALUE sütunu yok")
    values = pd.to_numeric(frame["OBS_VALUE"], errors="coerce")
    return pd.Series(values.to_numpy(), index=pd.to_datetime(frame["TIME_PERIOD"]), dtype=float).dropna()


def daily_rates(currency: str, fetch: Callable[[str], str], start: str) -> pd.Series:
    """Paranın günlük politika faizi serisi (kaynaktan). `start`: BIS'te istenen ilk gün (YYYY-AA-GG)."""
    if currency == "EUR":
        return parse_fred(fetch(FRED_URL.format(code="ECBDFR")))
    if currency == "USD":
        upper = parse_fred(fetch(FRED_URL.format(code="DFEDTARU")))
        lower = parse_fred(fetch(FRED_URL.format(code="DFEDTARL")))
        return midpoint(upper, lower)
    if currency == "TRY":
        return parse_bis(fetch(BIS_URL.format(area="TR", start=start)))
    raise ValueError(f"Bilinmeyen para birimi: {currency}")


def format_rate(value: float) -> str:
    """Dosyadaki biçim: en az iki ondalık (36.00, 2.50), gerekirse dört (3.875, 0.125)."""
    text = f"{value:.2f}"
    if abs(float(text) - value) > 1e-9:
        text = f"{value:.4f}".rstrip("0")
    return text


def check_daily(series: pd.Series, today: date) -> None:
    """Akıl kontrolü; geçmezse ValueError (dosya yazılmaz)."""
    if series.empty:
        raise ValueError("kaynak boş veri döndürdü")
    if ((series < LOW) | (series > HIGH)).any():
        bad = series[(series < LOW) | (series > HIGH)]
        raise ValueError(f"akla yatkın olmayan değer: {bad.index[0].date()} → {bad.iloc[0]:g}")
    last = series.index.max().date()
    if (today - last).days > STALE_DAYS:
        raise ValueError(f"kaynak güncel değil: son gün {last}")


def update_currency(currency: str, folder: Path, fetch: Callable[[str], str], today: date) -> dict:
    """Bir paranın dosyasını günceller. Döner: `{currency, status, added, last_date, notes, message}`."""
    entry = {"currency": currency, "status": "hata", "added": 0, "last_date": None, "notes": [], "message": ""}
    try:
        path = folder / f"{currency}.csv"
        existing = pd.read_csv(path, dtype={"date": str}) if path.is_file() else pd.DataFrame(
            columns=["date", "annual_pct"])
        if not existing.empty:  # BIS'ten son tarihten bir yıl öncesi istenir: son günün değeri de karşılaştırılır
            start = (pd.Timestamp(existing["date"].iloc[-1]) - pd.Timedelta(days=365)).date().isoformat()
        else:
            start = "2010-05-20"
        daily = daily_rates(currency, fetch, start)
        check_daily(daily, today)
        merged, notes = merge_rates(existing, change_points(daily))
        added = merged.iloc[len(existing):]
        entry.update(notes=notes, added=len(added), last_date=daily.index.max().date().isoformat())
        if added.empty:
            entry["status"] = "ayni"
            return entry
        lines = [f"{row.date},{format_rate(float(row.annual_pct))}" for row in added.itertuples(index=False)]
        if existing.empty:
            path.write_text("date,annual_pct\n" + "\n".join(lines) + "\n", encoding="utf-8")
        else:
            text = path.read_text(encoding="utf-8")
            path.write_text(text.rstrip("\n") + "\n" + "\n".join(lines) + "\n", encoding="utf-8")
        entry["status"] = "guncellendi"
    except Exception as exc:  # bir paranın hatası diğerlerini durdurmaz
        entry["message"] = f"{type(exc).__name__}: {exc}"
    return entry


def update_rates(fetch: Callable[[str], str] = fetch_text, folder: str | Path | None = None,
                 today: date | None = None) -> list[dict]:
    """EUR, USD ve TRY faiz dosyalarını günceller; para başına bir rapor satırı."""
    root = Path(folder) if folder is not None else default_rates_dir()
    day = today or date.today()
    return [update_currency(currency, root, fetch, day) for currency in SOURCES]


def main() -> int:
    report = update_rates()
    for entry in report:
        if entry["message"]:
            detail = entry["message"]
        else:
            detail = f"{entry['added']} yeni karar, kaynağın son günü {entry['last_date']}"
        print(f"faiz {entry['currency']} ({SOURCES[entry['currency']]}): {entry['status']} ({detail})")
        for note in entry["notes"]:
            print(f"  UYARI: {note}")
    return 1 if any(entry["status"] == "hata" for entry in report) else 0


if __name__ == "__main__":
    sys.exit(main())
