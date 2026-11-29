"""Nakit getirisi için faiz verisi yönetimi ve hesaplama modülü (G-051)."""

import os
from pathlib import Path
import pandas as pd
import numpy as np

def currency_of(ticker: str) -> str:
    """Varlık koduna göre para birimini döndürür.

    .IS ile bitenler TRY, .DE ile bitenler veya DAX endeksi EUR, diğerleri USD kabul edilir.
    """
    if ticker.endswith(".IS"):
        return "TRY"
    if ticker.endswith(".DE") or ticker == "^GDAXI":
        return "EUR"
    return "USD"

def load_rates(currency: str, rates_dir: str | None = None) -> pd.Series:
    """{rates_dir}/{currency}.csv dosyasından yıllık faiz verilerini yükler.

    Dosya yoksa veya okunamazsa boş bir Seri döndürür.
    """
    if rates_dir is None:
        rates_dir = os.environ.get("STRATLAB_FAIZ_DIR", "veri/faiz")
    
    path = Path(rates_dir) / f"{currency}.csv"
    if not path.exists():
        return pd.Series(dtype=float)
    
    try:
        df = pd.read_csv(path, parse_dates=["date"], index_col="date")
        if df.empty or "annual_pct" not in df.columns:
            return pd.Series(dtype=float)
        return df["annual_pct"].sort_index()
    except Exception:
        return pd.Series(dtype=float)

def daily_cash_returns(index: pd.DatetimeIndex, rates: pd.Series) -> pd.Series:
    """Verilen işlem günleri için nakdin günlük getirisini hesaplar.

    Gün i'nin getirisi, i-1. günde geçerli olan yıllık faiz (r) kullanılarak takvim günü
    farkı üzerinden hesaplanır: (1 + r/100) ^ (gün_farkı / 365) - 1.
    """
    if rates.empty or len(index) < 2:
        return pd.Series(0.0, index=index)
    
    # Her işlem gününe o tarihte geçerli olan en güncel faiz oranını ata
    rate_at_index = rates.reindex(index.union(rates.index)).ffill().reindex(index)
    
    returns = np.zeros(len(index))
    # Ardışık işlem günleri arasındaki takvim günü farkları
    days_diff = np.diff(index.to_numpy()).astype("timedelta64[D]").astype(int)
    
    # Başlangıç tarihindeki oran (r), bir sonraki işlem gününe kadar geçen sürenin getirisini belirler
    r = rate_at_index.iloc[:-1].fillna(0.0).to_numpy()
    returns[1:] = (1.0 + r / 100.0) ** (days_diff / 365.0) - 1.0
    
    return pd.Series(returns, index=index)
