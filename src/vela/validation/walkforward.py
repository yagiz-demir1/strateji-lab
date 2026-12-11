"""Kayan pencere (walk-forward) eğitim/test bölmesi (G-050) ve raporu (G-241).

Walk-forward: parametre geçmişin bir diliminde (eğitim) seçilir, hemen sonraki dilimde (test) ölçülür; pencere
kayarak tekrarlanır. Test dilimleri art arda eklenince "hiç görülmemiş veride" alınmış sonuç çıkar.
"""

import math
from typing import Any

import numpy as np
import pandas as pd

from vela.metrics import equity_metrics, finite_or_none
from vela.metrics.basic import annual_return, sharpe
from vela.validation.sharpe_test import sharpe_diff_test


def walk_forward_splits(
    index: pd.DatetimeIndex, train_years: int = 3, test_years: int = 1, step_years: int = 1, anchored: bool = False
) -> list[tuple[pd.DatetimeIndex, pd.DatetimeIndex]]:
    """Verilen tarih indeksini kayan eğitim ve test pencerelerine böler.

    Eğitim ve test çakışmaz; test eğitimden hemen sonra başlar.
    Örneğin 2015-2022 verisinde 3/1/1 ayarıyla 5 pencere oluşur:
    1. 2015-17 -> 2018
    2. 2016-18 -> 2019
    3. 2017-19 -> 2020
    4. 2018-20 -> 2021
    5. 2019-21 -> 2022
    anchored=True (genişleyen pencere): eğitim hep ilk yıldan başlar, sadece sonu kayar.
    """
    if index.empty:
        return []

    splits = []
    min_year = index.min().year
    max_year = index.max().year

    start_year = min_year
    train_end_year = min_year + train_years - 1
    while True:
        test_end_year = train_end_year + test_years

        if test_end_year > max_year:
            break

        # Yılları kapsayacak şekilde indeksleri filtrele
        train_idx = index[(index.year >= start_year) & (index.year <= train_end_year)]
        test_idx = index[(index.year > train_end_year) & (index.year <= test_end_year)]

        if not train_idx.empty and not test_idx.empty:
            splits.append((train_idx, test_idx))

        train_end_year += step_years
        if not anchored:
            start_year += step_years

    return splits


def beat_probability(beat: int, count: int) -> float | None:
    """Her pencerede yenme şansı yarı yarıyaysa en az `beat` pencerede yenme olasılığı (tek yönlü binom)."""
    if count <= 0:
        return None
    return float(sum(math.comb(count, k) for k in range(beat, count + 1)) / 2 ** count)


def _clean(value: Any) -> float:
    number = finite_or_none(value)
    return float(number) if number is not None else 0.0


def _curve(equity: pd.Series) -> list[dict]:
    return [{"time": day.date().isoformat(), "value": float(value)} for day, value in equity.items()]


def walk_forward_report(
    candidates: list[dict[str, Any]],
    bench_equity: pd.Series,
    train_years: int = 3,
    test_years: int = 1,
    anchored: bool = False,
    risk_free: pd.Series | None = None,
) -> dict[str, Any] | None:
    """Her pencerede eğitimde en yüksek Sharpe'ı veren adayı seçer, sonraki test diliminde ölçer.

    candidates: [{'params': dict, '_equity': pd.Series}] (aynı tarih indeksiyle, bütün dönem)
    bench_equity: al-tut sermaye eğrisi (aynı indeks)
    Pencere yoksa (veri kısa) None. Pencereler çakışmaz (adım = test süresi).

    Geleceğe bakma yok: seçim sadece eğitim günlerinin sermaye değerlerine bakar. Test diliminin ilk günü
    eğitimin son gününe göre ölçülür; o güne kadar strateji sadece geçmiş veriyle karar vermiştir.
    """
    index = bench_equity.index
    splits = walk_forward_splits(index, train_years=train_years, test_years=test_years, step_years=test_years,
                                 anchored=anchored)
    if not splits:
        return None

    windows = []
    test_returns: list[pd.Series] = []
    bench_returns: list[pd.Series] = []
    for train_idx, test_idx in splits:
        rf_train = risk_free.loc[train_idx] if risk_free is not None else None
        best, best_sr = None, -math.inf
        for cand in candidates:
            cand_sr = _clean(sharpe(cand["_equity"].loc[train_idx], cash_returns=rf_train))
            if best is None or cand_sr > best_sr:
                best, best_sr = cand, cand_sr

        equity = best["_equity"]
        with_start = index[index.get_loc(train_idx[-1]):index.get_loc(test_idx[-1]) + 1]  # eğitimin son günü + test
        test_eq, bench_eq = equity.loc[with_start], bench_equity.loc[with_start]
        rf_test = risk_free.loc[test_idx] if risk_free is not None else None
        test_ret = float(test_eq.iloc[-1] / test_eq.iloc[0] - 1.0)
        bench_ret = float(bench_eq.iloc[-1] / bench_eq.iloc[0] - 1.0)
        windows.append({
            "train_start": train_idx[0].date().isoformat(),
            "train_end": train_idx[-1].date().isoformat(),
            "test_start": test_idx[0].date().isoformat(),
            "test_end": test_idx[-1].date().isoformat(),
            "params": best["params"],
            "train_sharpe": best_sr,
            "train_annual": _clean(annual_return(equity.loc[train_idx])),
            "test_sharpe": _clean(sharpe(test_eq, cash_returns=rf_test)),
            "test_annual": _clean(annual_return(test_eq)),
            "test_return": test_ret,
            "bench_return": bench_ret,
            "beat": bool(test_ret > bench_ret),
        })
        test_returns.append(test_eq.pct_change().iloc[1:])
        bench_returns.append(bench_eq.pct_change().iloc[1:])

    start_day = splits[0][0][-1]
    oos_ret = pd.concat(test_returns)
    bench_ret_all = pd.concat(bench_returns)
    oos_equity = pd.concat([pd.Series([1.0], index=[start_day]), (1 + oos_ret).cumprod()])
    oos_bench = pd.concat([pd.Series([1.0], index=[start_day]), (1 + bench_ret_all).cumprod()])
    rf_oos = risk_free.loc[oos_ret.index] if risk_free is not None else None
    metrics = equity_metrics(oos_equity, cash_returns=rf_oos)
    bench_metrics = equity_metrics(oos_bench, cash_returns=rf_oos)

    # Verim oranı (walk-forward efficiency, Pardo): testteki yıllık getiri / eğitimdeki yıllık getirilerin ortalaması.
    # Eğitimde kazanmayan seçimde oran anlamsız: None.
    train_mean = float(np.mean([w["train_annual"] for w in windows]))
    efficiency = _clean(metrics["annual_return"]) / train_mean if train_mean > 0 else None

    # Testteki Sharpe al-tut'tan farklı mı: eşleştirilmiş blok önyükleme (iki yönlü p). Kısa seride hesaplanmaz.
    sharpe_p = None
    if len(oos_ret) >= 30:
        excess = oos_ret - rf_oos if rf_oos is not None else oos_ret
        bench_excess = bench_ret_all - rf_oos if rf_oos is not None else bench_ret_all
        sharpe_p = finite_or_none(sharpe_diff_test(excess, bench_excess, n_boot=1000)["p_value"])

    count = len(windows)
    beat = sum(1 for w in windows if w["beat"])
    return {
        "windows": windows,
        "count": count,
        "beat": beat,
        "beat_p": beat_probability(beat, count),
        "train_years": train_years,
        "test_years": test_years,
        "anchored": anchored,
        "oos_total_return": _clean(metrics["total_return"]),
        "oos_bench_return": _clean(bench_metrics["total_return"]),
        "oos_annual": _clean(metrics["annual_return"]),
        "oos_bench_annual": _clean(bench_metrics["annual_return"]),
        "oos_sharpe": _clean(metrics["sharpe"]),
        "oos_bench_sharpe": _clean(bench_metrics["sharpe"]),
        "oos_max_drawdown": _clean(metrics["max_drawdown"]),
        "oos_bench_max_drawdown": _clean(bench_metrics["max_drawdown"]),
        "efficiency": efficiency,
        "sharpe_p": sharpe_p,
        "distinct_params": len({repr(sorted(w["params"].items())) for w in windows}),
        "equity": _curve(oos_equity),
        "bench_equity": _curve(oos_bench),
    }
