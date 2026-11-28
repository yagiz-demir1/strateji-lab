"""Ayrılmış dönem (holdout) bölme işlemleri (G-030)."""

import pandas as pd


def split_holdout(df: pd.DataFrame, years: int = 2) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Verilen DataFrame'i geliştirme ve final (son years yıl) olarak böler.

    sınır = son tarih − years yıl (pd.DateOffset(years=years)).
    Final dönemi tarihi sınırdan büyük olan günler, geliştirme dönemi geri kalanıdır.
    Çakışma yoktur; birleşimleri orijinal df'ye eşittir.
    Veri `years` yıldan kısaysa geliştirme dönemi boş döner (final dönemi bütün veridir);
    ayrılmış dönem hiçbir durumda geliştirme dönemine karıştırılmaz.
    """
    if df.empty:
        return df.copy(), df.copy()

    last_date = df.index.max()
    cutoff_date = last_date - pd.DateOffset(years=years)

    holdout_df = df[df.index > cutoff_date].copy()
    dev_df = df[df.index <= cutoff_date].copy()
    return dev_df, holdout_df
