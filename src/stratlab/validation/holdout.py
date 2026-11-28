"""Ayrılmış dönem (holdout) bölme işlemleri (G-030) ve sabit final sınırı (G-045)."""

import os

import pandas as pd

from stratlab.config import HOLDOUT_START


def holdout_start() -> str | None:
    """Uygulamanın kullanacağı final dönemi başlangıcı (G-045).

    STRATLAB_HOLDOUT_START ortam değişkeni varsa o kullanılır (boş metin → None, yani kayan 2 yıl;
    testlerdeki kısa sahte veri için); yoksa config.HOLDOUT_START.
    """
    value = os.environ.get("STRATLAB_HOLDOUT_START")
    if value is None:
        return HOLDOUT_START
    value = value.strip()
    return value or None


def split_holdout(df: pd.DataFrame, years: int = 2, cutoff: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Verilen DataFrame'i geliştirme ve final (son years yıl) olarak böler.

    sınır = son tarih − years yıl (pd.DateOffset(years=years)).
    Final dönemi tarihi sınırdan büyük olan günler, geliştirme dönemi geri kalanıdır.
    Çakışma yoktur; birleşimleri orijinal df'ye eşittir.
    Veri `years` yıldan kısaysa geliştirme dönemi boş döner (final dönemi bütün veridir);
    ayrılmış dönem hiçbir durumda geliştirme dönemine karıştırılmaz.

    cutoff verilirse (G-045) final dönemi o tarih ve sonrasıdır; geliştirme dönemi öncesi.
    """
    if df.empty:
        return df.copy(), df.copy()

    if cutoff is not None:
        boundary = pd.Timestamp(cutoff)
        return df[df.index < boundary].copy(), df[df.index >= boundary].copy()

    last_date = df.index.max()
    cutoff_date = last_date - pd.DateOffset(years=years)

    holdout_df = df[df.index > cutoff_date].copy()
    dev_df = df[df.index <= cutoff_date].copy()
    return dev_df, holdout_df
