"""Fiyat verisi indirme ve yerel önbellek katmanı (G-010, G-046)."""

from collections.abc import Callable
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


def load_prices(
    ticker: str,
    start: str,
    end: str,
    source: Callable[..., pd.DataFrame] | None = None,
    cache_dir: str = ".cache/prices",
) -> pd.DataFrame:
    """Varlık başına artımlı fiyat önbelleği ile veri yükler (G-046).

    Önbellekte veri tek bir {ticker}.csv dosyasında tutulur. İstenen [start, end) aralığı
    önbellekte tamamen varsa kaynak çağrılmaz. Eksik baş veya son kısımlar varsa
    sadece eksik aralıklar kaynak fonksiyonundan indirilip birleştirilir.
    """
    cache_path = Path(cache_dir) / f"{ticker}.csv"
    req_start = pd.Timestamp(start)
    req_end = pd.Timestamp(end)

    cached_df = None
    if cache_path.exists():
        try:
            cached_df = pd.read_csv(cache_path, index_col=0, parse_dates=True)
            if not cached_df.empty:
                cached_df = cached_df[~cached_df.index.duplicated(keep="last")].sort_index()
        except Exception:
            cached_df = None

    def fetch_func(s: str, e: str) -> pd.DataFrame:
        if source is not None:
            raw = source(ticker, s, e)
        else:
            raw = _fetch_yfinance(ticker, s, e)
        if raw is None or raw.empty:
            return pd.DataFrame()
        df = raw.copy()
        df.columns = [str(col).lower() for col in df.columns]
        required = ["open", "high", "low", "close", "volume"]
        missing = [c for c in required if c not in df.columns]
        if missing:
            raise ValueError(f"Veride gerekli sütunlar eksik: {missing}")
        df = df[required]
        df.index = pd.to_datetime(df.index)
        return df[~df.index.duplicated(keep="last")].sort_index()

    final_df = cached_df

    if final_df is None or final_df.empty:
        final_df = fetch_func(req_start.strftime("%Y-%m-%d"), req_end.strftime("%Y-%m-%d"))
    else:
        cache_start = final_df.index.min()
        cache_end = final_df.index.max()

        if req_start < cache_start:
            pre_df = fetch_func(req_start.strftime("%Y-%m-%d"), cache_start.strftime("%Y-%m-%d"))
            if not pre_df.empty:
                final_df = pd.concat([pre_df, final_df])

        if req_end > cache_end:
            # yfinance [start, end) aralığında end gününü dahil etmez. Önbellek sonrasını
            # çekerken yfinance çağrısının bitiş tarihini bir gün sonrasına ayarlayarak
            # son günün (veya ara günlerin) eksik kalmasını önlüyoruz.
            next_day = (cache_end + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            fetch_end_str = req_end.strftime("%Y-%m-%d")
            if next_day > fetch_end_str:
                fetch_end_str = next_day
            post_df = fetch_func(next_day, fetch_end_str)
            if not post_df.empty:
                final_df = pd.concat([final_df, post_df])

    if final_df is None or final_df.empty:
        raise ValueError("Yüklenen fiyat verisi boş.")

    if not final_df.empty:
        final_df = final_df[~final_df.index.duplicated(keep="last")].sort_index()
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        final_df.to_csv(cache_path)

    filtered = final_df.loc[(final_df.index >= req_start) & (final_df.index < req_end)]
    return filtered
