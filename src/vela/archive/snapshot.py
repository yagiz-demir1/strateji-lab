"""Zaman damgalı piyasa verisi anlık görüntüleri (G-054).

Her gün indirilen kur, faiz ve emtia serilerini `{arsiv}/{tarih}/{ad}.csv`
olarak saklar; `as_known_on` o gün ve öncesindeki en son görüntüyü verir.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ARCHIVE_SERIES: dict[str, str] = {
    "usdtry": "TRY=X",
    "eurusd": "EURUSD=X",
    "eurtry": "EURTRY=X",
    "brent": "BZ=F",
    "altin": "GC=F",
    "abd10y": "^TNX",
    "vix": "^VIX",
}

_OHLCV = ["open", "high", "low", "close", "volume"]


def _fetch_yfinance(ticker: str, start: str, end: str) -> pd.DataFrame:
    """yfinance üzerinden bölünme ve temettü düzeltilmiş günlük veri çeker (önbelleksiz)."""
    import yfinance as yf

    df = yf.download(ticker, start=start, end=end, auto_adjust=True, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df.columns = [str(col).lower() for col in df.columns]
    return df


def _normalize(raw: pd.DataFrame | None) -> pd.DataFrame:
    """Kaynaktan gelen tabloyu küçük harfli OHLCV ve tarih indeksine çevirir."""
    if raw is None or raw.empty:
        return pd.DataFrame(columns=_OHLCV)
    df = raw.copy()
    df.columns = [str(col).lower() for col in df.columns]
    df.index = pd.to_datetime(df.index)
    cols = [c for c in _OHLCV if c in df.columns]
    return df[cols]


def _write_csv_with_stamp(path: Path, frame: pd.DataFrame) -> None:
    """CSV'yi UTC alma zamanı yorum satırıyla yazar."""
    stamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    body = frame.to_csv()
    path.write_text(f"# alindi: {stamp}\n{body}", encoding="utf-8")


def take_snapshot(
    asof: str,
    archive_dir: str | Path,
    source: Callable[..., pd.DataFrame] | None = None,
    lookback_days: int = 30,
    errors: list[tuple[str, str]] | None = None,
) -> list[str]:
    """Her arşiv serisi için son `lookback_days` günü indirir ve anlık görüntüye yazar.

    Dosya zaten varsa üzerine yazılmaz. Bir seri hata verirse ya da boş dönerse diğerleri yazılır;
    hata `{archive_dir}/{asof}/hatalar.txt` dosyasına eklenir (errors listesi verilmişse oraya da).
    Boş veri dosyaya yazılmaz: yazılsaydı o günün görüntüsü bir daha indirilmeden boş kalırdı.
    Döner: yeni yazılan dosya yolları.
    """
    if lookback_days < 1:
        raise ValueError("lookback_days değeri 1'den küçük olamaz.")

    fetch = source if source is not None else _fetch_yfinance
    asof_ts = pd.Timestamp(asof)
    start = (asof_ts - pd.Timedelta(days=lookback_days)).strftime("%Y-%m-%d")
    # yfinance gibi bitiş hariç: asof günü dahil olsun diye bir gün ileri.
    end = (asof_ts + pd.Timedelta(days=1)).strftime("%Y-%m-%d")

    day_dir = Path(archive_dir) / asof_ts.strftime("%Y-%m-%d")  # Timestamp verilse de klasör adı tarih
    day_dir.mkdir(parents=True, exist_ok=True)

    written: list[str] = []
    for name, ticker in ARCHIVE_SERIES.items():
        out_path = day_dir / f"{name}.csv"
        if out_path.is_file():
            continue
        try:
            frame = _normalize(fetch(ticker, start, end))
            if frame.empty or "close" not in frame.columns or frame["close"].dropna().empty:
                # yfinance hata vermeden boş tablo dönebilir; bu bir hatadır, boş görüntü değil.
                raise ValueError("kaynak boş veri döndürdü")
            _write_csv_with_stamp(out_path, frame)
            written.append(str(out_path))
        except Exception as exc:
            err_path = day_dir / "hatalar.txt"
            with err_path.open("a", encoding="utf-8") as fh:
                fh.write(f"{name} ({ticker}): {exc}\n")
            if errors is not None:
                errors.append((name, f"{type(exc).__name__}: {exc}"))
    return written


def as_known_on(name: str, day: str, archive_dir: str | Path) -> pd.DataFrame:
    """`day` ve öncesindeki en son anlık görüntüden o serinin verisini döndürür.

    Hiç uygun görüntü yoksa ValueError verir.
    """
    root = Path(archive_dir)
    if name not in ARCHIVE_SERIES:
        raise ValueError(f"Bilinmeyen arşiv serisi: {name}")
    if not root.is_dir():
        raise ValueError(f"Arşiv klasörü yok: {root}")

    day_ts = pd.Timestamp(day)
    candidates: list[tuple[pd.Timestamp, Path]] = []
    for child in root.iterdir():
        if not child.is_dir():
            continue
        try:
            asof_ts = pd.Timestamp(child.name)
        except (ValueError, TypeError):
            continue
        path = child / f"{name}.csv"
        if asof_ts <= day_ts and path.is_file():
            candidates.append((asof_ts, path))

    if not candidates:
        raise ValueError(
            f"{name} için {day} ve öncesinde anlık görüntü bulunamadı ({root})."
        )

    candidates.sort(key=lambda item: item[0])
    chosen = candidates[-1][1]
    return pd.read_csv(chosen, index_col=0, parse_dates=True, comment="#")
