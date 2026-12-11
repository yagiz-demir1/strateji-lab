"""Kayan pencere (walk-forward) eğitim/test bölmesi (G-050)."""

import pandas as pd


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


