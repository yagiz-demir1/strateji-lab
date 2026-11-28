"""Ayrılmış dönem (holdout) bölme işlemleri (G-030)."""

import pandas as pd


def split_holdout(df: pd.DataFrame, years: int = 2) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Verilen DataFrame'i geliştirme ve final (son years yıl) olarak böler.

    sınır = son tarih − years yıl (pd.DateOffset(years=years)).
    Final dönemi tarihi sınırdan büyük olan günler, geliştirme dönemi geri kalanıdır.
    Çakışma yoktur; birleşimleri orijinal df'ye eşittir.
    Eğer veri süresi yıllar aralığından kısa ise (örneğin kısa test verileri), bölünme yapılamaz;
    bu durumda geliştirme dönemi bütün veriyi alır, final dönemi ise boş döner.
    """
    if df.empty:
        return df.copy(), df.copy()

    last_date = df.index.max()
    cutoff_date = last_date - pd.DateOffset(years=years)

    holdout_df = df[df.index > cutoff_date].copy()
    dev_df = df[df.index <= cutoff_date].copy()

    # Kısa test verileri için (ör. 300 iş günü / ~1 yıl), geliştirme dönemi boş kalırsa
    # ayrılmış dönem mantığı yerine tüm veri geliştirme dönemine bırakılır.
    if dev_df.empty and not holdout_df.empty:
        return holdout_df.copy(), df.iloc[0:0].copy()

    return dev_df, holdout_df
