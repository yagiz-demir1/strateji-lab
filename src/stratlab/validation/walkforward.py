"""Kayan pencere (walk-forward) değerlendirmesi ve eğit/test arayüzü (G-050)."""

from typing import Protocol

import pandas as pd

from stratlab.engine.backtest import run_backtest


class Model(Protocol):
    """Model protokolü: fit (eğitim) ve positions (pozisyon üretme) metotları."""

    def fit(self, train_prices: pd.DataFrame) -> dict:
        ...

    def positions(self, prices: pd.DataFrame, params: dict) -> pd.Series:
        ...


class FixedModel:
    """Sabit parametreli model: fit parametreleri aynen döndürür."""

    def __init__(self, strategy_name: str, params: dict):
        self.strategy_name = strategy_name
        self.params = params

    def fit(self, train_prices: pd.DataFrame) -> dict:
        return self.params

    def positions(self, prices: pd.DataFrame, params: dict) -> pd.Series:
        from stratlab.strategies.registry import get as get_strategy

        # G-047/G-049: Strateji kayıt sistemindeki fonksiyonlar DataFrame bekler.
        strat_func = get_strategy(self.strategy_name).func
        return strat_func(prices, **params)


def walk_forward_splits(
    index: pd.DatetimeIndex, train_years: int = 3, test_years: int = 1, step_years: int = 1
) -> list[tuple[pd.DatetimeIndex, pd.DatetimeIndex]]:
    """Verilen tarih indeksini kayan eğitim ve test pencerelerine böler.

    Eğitim ve test çakışmaz; test eğitimden hemen sonra başlar.
    Örneğin 2015-2022 verisinde 3/1/1 ayarıyla 5 pencere oluşur:
    1. 2015-17 -> 2018
    2. 2016-18 -> 2019
    3. 2017-19 -> 2020
    4. 2018-20 -> 2021
    5. 2019-21 -> 2022
    """
    if index.empty:
        return []

    splits = []
    min_year = index.min().year
    max_year = index.max().year

    start_year = min_year
    while True:
        train_end_year = start_year + train_years - 1
        test_end_year = train_end_year + test_years

        if test_end_year > max_year:
            break

        # Yılları kapsayacak şekilde indeksleri filtrele
        train_idx = index[(index.year >= start_year) & (index.year <= train_end_year)]
        test_idx = index[(index.year > train_end_year) & (index.year <= test_end_year)]

        if not train_idx.empty and not test_idx.empty:
            splits.append((train_idx, test_idx))

        start_year += step_years

    return splits


def walk_forward(
    prices: pd.DataFrame,
    model: Model,
    splits: list[tuple[pd.DatetimeIndex, pd.DatetimeIndex]],
    cost_bps: float = 10.0,
) -> dict:
    """Her pencerede fit ile eğitim yapıp test pencerelerinde backtest çalıştırır ve birleştirir.

    Her pencerede `fit` sadece eğitim verisini görür; pozisyon eğitim + test verisiyle hesaplanır
    (göstergeler geçmişi kullanabilsin), ama sadece test günlerinin pozisyonu alınır. Bütün test
    pencerelerinin pozisyonları birleştirilip tek bir backtest'ten geçirilir: pencere sınırındaki günün
    getirisi kaybolmaz ve pozisyon değişmiyorsa pencere başında yeniden giriş maliyeti düşülmez
    (G-050 incelemesi). Test pencereleri arasında boşluk varsa (ör. step_years > test_years) o günlerde
    nakitte durulur. Test pencereleri çakışırsa ValueError.

    Döner: 'equity' (sadece test günlerinin birleşik sermaye eğrisi) ve 'table' (pencere başına
    getiri, al-tut getirisi ve seçilen parametreler).
    """
    test_positions = []
    fitted = []
    for train_idx, test_idx in splits:
        params = model.fit(prices.loc[train_idx])
        combined_idx = train_idx.union(test_idx).sort_values()
        full_pos = model.positions(prices.loc[combined_idx], params)
        test_positions.append(full_pos.loc[test_idx])
        fitted.append(params)

    if not test_positions:
        return {"equity": pd.Series(dtype=float), "table": pd.DataFrame()}

    positions = pd.concat(test_positions)
    if positions.index.has_duplicates:
        raise ValueError("Test pencereleri çakışıyor; her test günü tek bir pencerede olmalı.")
    positions = positions.sort_index()

    # Birinci test gününden sonuncusuna kadar bütün işlem günleri; pencere dışı günlerde nakit (0).
    span = prices.index[(prices.index >= positions.index[0]) & (prices.index <= positions.index[-1])]
    full_positions = positions.reindex(span).fillna(0)
    close = prices["close"].loc[span]
    equity_full = run_backtest(close, full_positions, cost_bps=cost_bps)["equity"]

    table_rows = []
    for i, ((_, test_idx), params) in enumerate(zip(splits, fitted, strict=True)):
        start_loc = span.get_loc(test_idx[0])
        end_value = equity_full.loc[test_idx[-1]]
        start_value = equity_full.iloc[start_loc - 1] if start_loc > 0 else 1.0
        bench_start = close.iloc[start_loc - 1] if start_loc > 0 else close.loc[test_idx[0]]
        table_rows.append({
            "pencere": i + 1,
            "baslangic": test_idx[0].strftime("%Y-%m-%d"),
            "bitis": test_idx[-1].strftime("%Y-%m-%d"),
            "getiri": float(end_value / start_value - 1.0),
            "bench_total_return": float(close.loc[test_idx[-1]] / bench_start - 1.0),
            "params": params,
        })

    return {
        "equity": equity_full.loc[positions.index],
        "table": pd.DataFrame(table_rows),
    }
