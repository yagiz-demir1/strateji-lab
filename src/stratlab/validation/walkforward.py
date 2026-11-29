"""Kayan pencere (walk-forward) değerlendirmesi ve eğit/test arayüzü (G-050)."""

from typing import Any, Protocol
import pandas as pd

from stratlab.engine.backtest import run_backtest
from stratlab.metrics import total_return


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

    Döner: 'equity' (birleşik sermaye eğrisi) ve 'table' (pencere bazlı metrikler).
    """
    table_rows = []
    all_equity_parts = []
    cumulative_equity = 1.0

    for i, (train_idx, test_idx) in enumerate(splits):
        train_prices = prices.loc[train_idx]
        params = model.fit(train_prices)

        # Pozisyon üretimi için gerekli geçmiş gösterge hesapları adına eğitim + test verisi verilir.
        # Ancak backtest sadece test döneminde çalıştırılır (geleceğe bakma yok).
        combined_idx = train_idx.union(test_idx).sort_values()
        combined_prices = prices.loc[combined_idx]

        full_pos = model.positions(combined_prices, params)
        test_pos = full_pos.loc[test_idx]
        test_close = prices["close"].loc[test_idx]

        bt_res = run_backtest(test_close, test_pos, cost_bps=cost_bps)
        test_equity_raw = bt_res["equity"]

        # Sermaye eğrisini önceki pencerelerle birleştir
        normalized_equity = test_equity_raw * cumulative_equity
        all_equity_parts.append(normalized_equity)
        cumulative_equity = normalized_equity.iloc[-1]

        strat_ret = total_return(test_equity_raw)
        # Al-tut getirisi (test döneminin başından sonuna)
        bench_ret = (test_close.iloc[-1] / test_close.iloc[0]) - 1.0 if len(test_close) > 1 else 0.0

        table_rows.append({
            "pencere": i + 1,
            "baslangic": test_idx[0].strftime("%Y-%m-%d"),
            "bitis": test_idx[-1].strftime("%Y-%m-%d"),
            "getiri": strat_ret,
            "bench_total_return": bench_ret,
        })

    combined_equity = pd.concat(all_equity_parts) if all_equity_parts else pd.Series(dtype=float)
    table_df = pd.DataFrame(table_rows)

    return {
        "equity": combined_equity,
        "table": table_df,
    }
