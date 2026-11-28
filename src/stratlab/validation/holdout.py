"""Ayrılmış dönem (holdout) bölme işlemleri ve sabit tarih / cut-off yönetimi (G-030, G-045)."""

import os
import pandas as pd
from stratlab.config import HOLDOUT_START


def holdout_start() -> str | None:
    """Ortam değişkeninden veya config'den ayrılmış dönem başlangıç tarihini döndürür.

    STRATLAB_HOLDOUT_START ortam değişkeni set edilmişse onu döner (boş ise None).
    Yoksa stratlab.config.HOLDOUT_START değerini döner.
    """
    env_val = os.environ.get("STRATLAB_HOLDOUT_START")
    if env_val is not None:
        if env_val.strip() == "":
            return None
        return env_val.strip()
    return HOLDOUT_START


def split_holdout(df: pd.DataFrame, years: int = 2, cutoff: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Verilen DataFrame'i geliştirme ve final dönemi olarak böler.

    cutoff parametresi verilirse (veya holdout_start() ile sağlanırsa), final dönemi tarihi
    cutoff ve sonrasındaki günleri kapsar; geliştirme dönemi cutoff'tan önceki günlerdir.
    cutoff None ise eski davranış geçerlidir: son tarihten geriye years yıl.
    """
    if df.empty:
        return df.copy(), df.copy()

    if cutoff is None:
        cutoff = holdout_start()

    if cutoff is not None:
        cutoff_ts = pd.Timestamp(cutoff)
        holdout_df = df[df.index >= cutoff_ts].copy()
        dev_df = df[df.index < cutoff_ts].copy()
        return dev_df, holdout_df

    last_date = df.index.max()
    cutoff_date = last_date - pd.DateOffset(years=years)

    holdout_df = df[df.index > cutoff_date].copy()
    dev_df = df[df.index <= cutoff_date].copy()
    return dev_df, holdout_df
