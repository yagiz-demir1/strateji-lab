"""Strateji ve al-tut performans metriklerini yan yana karşılaştıran tablo modülü (G-025)."""

import pandas as pd

from stratlab.metrics import METRIC_LABELS, equity_metrics


def comparison_table(
    strategy_equity: pd.Series,
    benchmark_equity: pd.Series,
    cash_returns: pd.Series | None = None,
) -> pd.DataFrame:
    """Strateji ve al-tut sermaye eğrilerini temel metrikler üzerinden karşılaştıran DataFrame üretir.

    Sütunlar: Strateji, Al-tut, Fark (Strateji - Al-tut).
    İndeksler: Toplam Getiri, Yıllık Getiri, Yıllık Volatilite, Sharpe Oranı, En Büyük Düşüş.
    cash_returns verilirse Sharpe nakit getirisine göre fazla getiriyle hesaplanır (G-052; metriklerle aynı).
    """
    strategy = equity_metrics(strategy_equity, cash_returns)
    benchmark = equity_metrics(benchmark_equity, cash_returns)
    rows = []
    for key in METRIC_LABELS:
        s_val, b_val = strategy[key], benchmark[key]
        diff = s_val - b_val if pd.notna(s_val) and pd.notna(b_val) else float("nan")
        rows.append({"Strateji": s_val, "Al-tut": b_val, "Fark": diff})

    return pd.DataFrame(rows, index=list(METRIC_LABELS.values()))
