"""Döviz kurları ve para birimi dönüştürme katmanı (G-058)."""

from collections.abc import Callable
import os
import pandas as pd
from stratlab.data.loader import load_prices

FX_TICKERS = {
    "TRY": "TRY=X",
    "EUR": "EURUSD=X",
}


def usd_per_unit(
    currency: str,
    index: pd.DatetimeIndex | pd.Index,
    start: str,
    end: str,
    source: Callable[..., pd.DataFrame] | None = None,
    cache_dir: str | os.PathLike | None = None,
) -> pd.Series:
    """Verilen günler için 1 birim yerel paranın USD değerini döndürür (G-058).

    USD -> 1.0
    TRY -> 1 / (TRY=X kapanışı)
    EUR -> EURUSD=X kapanışı

    Kur, load_prices ile yüklenir ve index'e o güne kadarki son değerle (ffill) hizalanır.
    İlk günler için kur yoksa ya da para birimi bilinmiyorsa ValueError verir.
    """
    index = pd.DatetimeIndex(index)
    if currency == "USD":
        return pd.Series(1.0, index=index, dtype=float)

    if currency not in FX_TICKERS:
        raise ValueError(f"Bilinmeyen ya da desteklenmeyen para birimi: {currency}")

    ticker = FX_TICKERS[currency]
    fx_df = load_prices(ticker, start, end, source=source, cache_dir=cache_dir)
    if fx_df.empty or "close" not in fx_df.columns:
        raise ValueError(f"{currency} için kur verisi yüklenemedi.")

    fx_close = fx_df["close"].astype(float)
    if currency == "TRY":
        rate_series = 1.0 / fx_close
    elif currency == "EUR":
        rate_series = fx_close

    full_idx = rate_series.index.union(index).unique().sort_values()
    aligned = rate_series.reindex(full_idx).ffill().reindex(index)

    if aligned.isna().any():
        raise ValueError(f"{currency} için başlangıç tarihlerinde kur verisi eksik.")

    return aligned


def to_usd(
    close: pd.Series,
    currency: str,
    start: str,
    end: str,
    source: Callable[..., pd.DataFrame] | None = None,
    cache_dir: str | os.PathLike | None = None,
) -> pd.Series:
    """Fiyat serisini verilen para biriminden USD'ye dönüştürür."""
    usd_rates = usd_per_unit(
        currency,
        close.index,
        start,
        end,
        source=source,
        cache_dir=cache_dir,
    )
    return close * usd_rates
