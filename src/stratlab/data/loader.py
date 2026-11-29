"""Fiyat verisi indirme ve yerel önbellek katmanı (G-010, G-046)."""

from collections.abc import Callable
import json
from pathlib import Path
import pandas as pd


def _fetch_yfinance(ticker: str, start: str, end: str) -> pd.DataFrame:
    """yfinance üzerinden bölünme ve temettü düzeltilmiş günlük fiyat verisini çeker."""
    import yfinance as yf

    df = yf.download(ticker, start=start, end=end, auto_adjust=True, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df.columns = [str(col).lower() for col in df.columns]
    return df


REQUIRED_COLUMNS = ["open", "high", "low", "close", "volume"]


def _normalize(raw: pd.DataFrame | None) -> pd.DataFrame:
    """Kaynaktan gelen veriyi küçük harfli OHLCV sütunlarına ve tarih indeksine çevirir; boşsa boş tablo."""
    if raw is None or raw.empty:
        return pd.DataFrame(columns=REQUIRED_COLUMNS)
    df = raw.copy()
    df.columns = [str(col).lower() for col in df.columns]
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Veride gerekli sütunlar eksik: {missing}")
    df = df[REQUIRED_COLUMNS]
    df.index = pd.to_datetime(df.index)
    return df


def _read_coverage(meta_path: Path, cached: pd.DataFrame) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    """Önbellekte hangi tarih aralığının daha önce istendiğini okur (yoksa verinin ilk ve son günü)."""
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return pd.Timestamp(meta["start"]), pd.Timestamp(meta["end"])
    if cached.empty:
        return None
    return cached.index.min(), cached.index.max()


_CSV_MEMO: dict[tuple, pd.DataFrame] = {}
_CSV_MEMO_MAX = 64


def _read_cache_csv(cache_path: Path) -> pd.DataFrame:
    """Önbellek CSV'sini okur; aynı dosya (yol, değişme zamanı, boyut) bu süreçte tekrar okunmaz.

    Toplu çalıştırmada aynı varlık her strateji için yeniden yükleniyordu; okuma süresinin yarısı buydu.
    Dosya değişirse (yeni veri eklenirse) anahtar değişir ve yeniden okunur. Her çağrı bir kopya döndürür.
    float_precision="round_trip": okunan değerler kaynaktan gelenlerle bit bit aynıdır (G-049 incelemesi).
    """
    stat = cache_path.stat()
    key = (str(cache_path.resolve()), stat.st_mtime_ns, stat.st_size)
    frame = _CSV_MEMO.get(key)
    if frame is None:
        frame = pd.read_csv(cache_path, index_col=0, parse_dates=True, float_precision="round_trip")
        if len(_CSV_MEMO) >= _CSV_MEMO_MAX:
            _CSV_MEMO.pop(next(iter(_CSV_MEMO)))
        _CSV_MEMO[key] = frame
    return frame.copy()


def load_prices(
    ticker: str,
    start: str,
    end: str,
    source: Callable[..., pd.DataFrame] | None = None,
    cache_dir: str = ".cache/prices",
) -> pd.DataFrame:
    """Tarih indeksli OHLCV fiyat verisini varlık başına artımlı önbellekle yükler (G-010, G-046).

    Önbellek varlık başına tek dosyadır ({ticker}.csv) ve yanında daha önce istenen tarih aralığını
    tutan {ticker}.json bulunur. İstenen aralık bu aralığın içindeyse kaynak çağrılmaz; dışında kalan
    baş ya da son kısım varsa sadece o kısım indirilip birleştirilir (aynı tarihte yeni veri geçerli).
    Dönen veri [start, end) aralığıdır (yfinance gibi bitiş günü hariç); aynı istek önbelleğin
    geçmişinden bağımsız olarak hep aynı veriyi verir.
    Not: aralığın kaydı tatil ve hafta sonları yüzünden gereksiz indirme yapılmasını önler.
    """
    fetch = source if source is not None else _fetch_yfinance
    req_start, req_end = pd.Timestamp(start), pd.Timestamp(end)
    cache_path = Path(cache_dir) / f"{ticker}.csv"
    meta_path = Path(cache_dir) / f"{ticker}.json"

    cached = _read_cache_csv(cache_path) if cache_path.exists() else _normalize(None)
    coverage = _read_coverage(meta_path, cached)

    parts = [cached]
    if coverage is None:
        parts.append(_normalize(fetch(ticker, start, end)))
        new_start, new_end = req_start, req_end
    else:
        cov_start, cov_end = coverage
        if req_start < cov_start:
            parts.insert(0, _normalize(fetch(ticker, start, cov_start.strftime("%Y-%m-%d"))))
        if req_end > cov_end:
            parts.append(_normalize(fetch(ticker, cov_end.strftime("%Y-%m-%d"), end)))
        new_start, new_end = min(req_start, cov_start), max(req_end, cov_end)

    non_empty = [p for p in parts if not p.empty]
    merged = pd.concat(non_empty) if non_empty else _normalize(None)
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()

    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    if len(parts) > 1 or not meta_path.exists():
        merged.to_csv(cache_path)
        meta_path.write_text(json.dumps({"start": new_start.strftime("%Y-%m-%d"),
                                         "end": new_end.strftime("%Y-%m-%d")}), encoding="utf-8")

    if merged.empty:
        raise ValueError(f"{ticker} için veri boş döndü veya bulunamadı.")
    # Bitiş günü hariç (yfinance ile aynı): sonuç önbelleğin geçmişine bağlı olmasın, hep aynı olsun.
    df = merged.loc[(merged.index >= req_start) & (merged.index < req_end)].copy()
    if df.empty:
        raise ValueError(f"{ticker} için veri boş döndü veya bulunamadı.")
    inferred = pd.infer_freq(df.index) if len(df) >= 3 else None
    if inferred is not None:
        df.index.freq = inferred
    return df
