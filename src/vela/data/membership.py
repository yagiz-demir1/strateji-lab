"""Endeks üyelik geçmişi (hayatta kalma yanılgısı, güvenilirlik denetimi 2, 07.12).

Endeks listeleri (`semboller.csv` `indices`) bugünkü üyelerdir. Geçmişe dönük testte bugünkü üyeleri kullanmak
sonucu yukarı saptırır: endeksten düşen ya da batan şirketler testte yoktur, sonradan yükselip endekse girenler
baştan beri vardır (hayatta kalma yanılgısı).

`veri/endeks_degisiklikleri.csv` (`date,index,symbol,change`; change "giris" ya da "cikis") günlük endeks kontrolü
(`.github/kontrol/endeks_guncelle.py`) tarafından doldurulur. Çıkış günü üye sayılmaz (pozisyon o günün
kapanışında kapanır), giriş günü üye sayılır.

Kayıt `RECORDING_START`'ta başladı; ücretsiz kaynaklarda geçmiş üye listesi yok. Bu yüzden:
- bir sembolün ilk kaydından önceki günler için o kaydın tersi geçerlidir (ilk kayıt "cikis" ise önceden üyeydi);
- hiç kaydı olmayan sembolde bugünkü durum bütün geçmişe uygulanır (yanılgı burada kalır ve not edilir).
Ortam değişkeni `VELA_UYELIK_DOSYASI` başka dosya gösterir (testler).
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

RECORDING_START = "2026-12-07"
COLUMNS = ["date", "index", "symbol", "change"]
CHANGES = ("giris", "cikis")
# Üyelik kuralı uygulanan listeler: `semboller.csv`'deki endeks etiketleri.
INDEX_TAGS = ("BIST30", "BIST100", "DAX40", "MDAX", "NASDAQ100", "SP100", "FTSE100", "N225")

_REPO_FILE = Path(__file__).resolve().parents[3] / "veri" / "endeks_degisiklikleri.csv"


def _path(path: str | Path | None) -> Path:
    if path is not None:
        return Path(path)
    if os.environ.get("VELA_UYELIK_DOSYASI"):
        return Path(os.environ["VELA_UYELIK_DOSYASI"])
    return _REPO_FILE if _REPO_FILE.is_file() else Path("veri") / "endeks_degisiklikleri.csv"


def load_events(path: str | Path | None = None) -> pd.DataFrame:
    """Değişiklik kayıtları, tarihe göre sıralı. Dosya yoksa boş tablo; bozuksa ValueError."""
    file = _path(path)
    if not file.is_file():
        return pd.DataFrame(columns=COLUMNS)
    events = pd.read_csv(file, dtype=str).fillna("")
    if list(events.columns) != COLUMNS:
        raise ValueError(f"{file.name}: sütunlar {', '.join(COLUMNS)} olmalı.")
    bad = events[~events["change"].isin(CHANGES)]
    if not bad.empty:
        raise ValueError(f"{file.name}: bilinmeyen değişiklik {bad['change'].iloc[0]!r} (giris ya da cikis olmalı).")
    events["date"] = pd.to_datetime(events["date"], format="%Y-%m-%d")
    return events.sort_values("date", kind="stable").reset_index(drop=True)


def member_mask(index: str, symbol: str, dates, current: bool, path: str | Path | None = None,
                events: pd.DataFrame | None = None) -> pd.Series:
    """Her gün için sembol o gün endeksin üyesi miydi? `current`: bugün üye mi (kaydı yoksa geçmişe uygulanır)."""
    dates = pd.DatetimeIndex(dates)
    events = load_events(path) if events is None else events
    own = events[(events["index"] == index) & (events["symbol"] == symbol)]
    if own.empty:
        return pd.Series(bool(current), index=dates)
    state = own["change"].iloc[0] == "cikis"  # ilk kayıttan önce: kaydın tersi
    mask = pd.Series(state, index=dates)
    naive = dates.tz_localize(None) if dates.tz is not None else dates
    for day, change in zip(own["date"], own["change"]):
        mask[naive >= day] = change == "giris"
    return mask


def former_members(index: str, path: str | Path | None = None, events: pd.DataFrame | None = None) -> list[str]:
    """Endeksten çıkmış (son kaydı "cikis" olan) semboller, ilk çıkış sırasıyla."""
    events = load_events(path) if events is None else events
    own = events[events["index"] == index]
    last = own.groupby("symbol", sort=False)["change"].last()
    return [symbol for symbol, change in last.items() if change == "cikis"]


def survivorship_note(index: str, start, path: str | Path | None = None) -> str | None:
    """Test kayıt başlangıcından önce başlıyorsa hayatta kalma yanılgısı notu; endeks listesi değilse None."""
    if index not in INDEX_TAGS or pd.Timestamp(start) >= pd.Timestamp(RECORDING_START):
        return None
    # G-360 (11.12): sapma ölçüldü (vela-veri `olcum/hayatta_kalma.py`, S&P 500 2006–2025 eşit ağırlık): bugünkü
    # üyelerle yıllık %16,5 / Sharpe 0,84; o gün üye olanlarla %11,6 / 0,62; gerçek eşit ağırlıklı fon (RSP) %9,7.
    # Trend stratejisinde 2,8 puan; strateji−al-tut farkında ~2 puan. Her 5 yıllık dilimde 4–6 puan.
    return (f"{index} üyelik geçmişi {RECORDING_START}'den beri kayıtlı; öncesi için bugünkü üyeler kullanıldı "
            "(hayatta kalma yanılgısı: endeksten düşen ya da batan şirketler testte yok). Ölçüm: S&P 500'de "
            "2006–2025 testinde bugünkü üyeler, o gün endekste olanlara göre yılda ~5–7 puan fazla getiri ve ~0,2 "
            "fazla Sharpe gösterdi; strateji ile al-tut farkı da ~2 puan saptı. Bu sonuç büyük olasılıkla olduğundan iyi.")
