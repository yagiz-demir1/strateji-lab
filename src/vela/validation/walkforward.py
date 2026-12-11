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

DAYS_PER_YEAR = 252
MIN_TRAIN_SHARE = 0.75  # eğitim diliminin en az bu kadarı veride olmalı (veri yıl ortasında başlıyorsa ilk pencere düşer)
MIN_TEST_SHARE = 0.5  # test dilimi için aynısı (son yıl çoğu zaman yarım: geliştirme dönemi sınırı)
MIN_TRAIN_ANNUAL = 0.01  # verim oranının paydası: eğitimde yıllık %1'den az kazanç varsa oran anlamsız büyür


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
    return [{"time": day.date().isoformat(), "value": _clean(value)} for day, value in equity.items()]


def _finite_returns(equity: pd.Series) -> pd.Series:
    """Günlük getiriler (ilk gün hariç); sermaye 0'a inince çıkan NaN/sonsuz 0 sayılır (eğri 0'da kalır)."""
    returns = equity.pct_change().iloc[1:]
    return returns.replace([np.inf, -np.inf], np.nan).fillna(0.0)


def _window_sharpes(equities: list[pd.Series], index: pd.DatetimeIndex, windows: list[pd.DatetimeIndex],
                    risk_free: pd.Series | None) -> list[np.ndarray]:
    """Her pencere için bütün adayların Sharpe'ı (`metrics.basic.sharpe` ile aynı tanım; tanımsız → 0).

    Adayların günlük getirileri tek tabloda tutulur ve pencere başına bir kez hesaplanır (G-244); eskiden her
    pencere × her aday için ayrı pandas hesabı yapılıyordu (36 aday × 17 pencere = 612 çağrı). Getirisinde
    sonsuz/boş gün olan aday ve ardışık günlerden oluşmayan pencere için `sharpe()` çağrılır (sonuç aynı kalsın).
    """
    values = np.array([equity.to_numpy(dtype=float) for equity in equities])
    with np.errstate(divide="ignore", invalid="ignore"):
        returns = values[:, 1:] / values[:, :-1] - 1.0  # returns[:, j]: j+1. günün getirisi
    regular = np.isfinite(returns).all(axis=1)
    cash = risk_free.to_numpy(dtype=float)[1:] if risk_free is not None else None
    result = []
    for window in windows:
        positions = index.get_indexer(window)
        first, last = int(positions[0]), int(positions[-1])
        contiguous = first >= 0 and last - first + 1 == len(positions)
        sharpes = np.zeros(len(equities))
        if contiguous and last - first >= 2:  # pencerenin ilk gününün getirisi yoktur: last - first getiri
            part = returns[:, first:last]
            std = part.std(axis=1, ddof=1)
            excess = part - cash[first:last] if cash is not None else part
            with np.errstate(divide="ignore", invalid="ignore"):
                fast = excess.mean(axis=1) / std * np.sqrt(252)
            sharpes = np.where(regular & (std > 0) & np.isfinite(fast), fast, 0.0)
        for number, equity in enumerate(equities):
            if contiguous and regular[number]:
                continue
            sharpes[number] = _clean(sharpe(equity.loc[window],
                                            cash_returns=risk_free.loc[window] if risk_free is not None else None))
        result.append(sharpes)
    return result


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
    Pencere yoksa (veri kısa) None. Pencereler çakışmaz (adım = test süresi). Eğitimi %75'ten, testi yarıdan kısa
    kalan pencere (verinin başı/sonu yarım yılsa) atlanır.

    Geleceğe bakma yok: seçim sadece eğitim günlerinin sermaye değerlerine bakar. Test diliminin ilk günü
    eğitimin son gününe göre ölçülür; o güne kadar strateji sadece geçmiş veriyle karar vermiştir.
    """
    index = bench_equity.index
    splits = [(train, test) for train, test in walk_forward_splits(
        index, train_years=train_years, test_years=test_years, step_years=test_years, anchored=anchored)
        # Kısa dilim yıllıklaştırılınca abartılı çıkar (14 günde %4 → yıllık %114): yarım dilimler atlanır.
        if len(train) >= MIN_TRAIN_SHARE * DAYS_PER_YEAR * train_years
        and len(test) >= MIN_TEST_SHARE * DAYS_PER_YEAR * test_years]
    if not splits:
        return None

    windows = []
    test_returns: list[pd.Series] = []
    bench_returns: list[pd.Series] = []
    train_sharpes = _window_sharpes([cand["_equity"] for cand in candidates], index,
                                    [train_idx for train_idx, _ in splits], risk_free)
    for (train_idx, test_idx), sharpes in zip(splits, train_sharpes):
        # Eğitim penceresinde Sharpe'ı en yüksek aday; eşitlikte listede önce gelen.
        chosen = int(np.argmax(sharpes))
        best, best_sr = candidates[chosen], float(sharpes[chosen])

        equity = best["_equity"]
        with_start = index[index.get_loc(train_idx[-1]):index.get_loc(test_idx[-1]) + 1]  # eğitimin son günü + test
        test_eq, bench_eq = equity.loc[with_start], bench_equity.loc[with_start]
        rf_test = risk_free.loc[test_idx] if risk_free is not None else None
        test_ret = _clean(test_eq.iloc[-1] / test_eq.iloc[0] - 1.0)
        bench_ret = _clean(bench_eq.iloc[-1] / bench_eq.iloc[0] - 1.0)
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
        test_returns.append(_finite_returns(test_eq))
        bench_returns.append(_finite_returns(bench_eq))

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
    efficiency = _clean(metrics["annual_return"]) / train_mean if train_mean >= MIN_TRAIN_ANNUAL else None

    # Testteki Sharpe al-tut'tan farklı mı: eşleştirilmiş blok önyükleme (iki yönlü p). Kısa seride hesaplanmaz.
    sharpe_p = sharpe_diff = None
    if len(oos_ret) >= 30:
        excess = oos_ret - rf_oos if rf_oos is not None else oos_ret
        bench_excess = bench_ret_all - rf_oos if rf_oos is not None else bench_ret_all
        tested = sharpe_diff_test(excess, bench_excess, n_boot=1000)
        sharpe_p, sharpe_diff = finite_or_none(tested["p_value"]), finite_or_none(tested["diff"])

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
        "sharpe_diff": sharpe_diff,  # testin ölçtüğü fark (p değeriyle aynı tanım)
        "distinct_params": len({repr(sorted(w["params"].items())) for w in windows}),
        "equity": _curve(oos_equity),
        "bench_equity": _curve(oos_bench),
    }
