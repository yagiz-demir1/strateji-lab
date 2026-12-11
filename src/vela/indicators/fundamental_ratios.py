"""Finansal oranlar gösterge olarak (G-285): `fk() < 10`, `g.pddd()`, kural kurucu ve grafikte alt panel.

Değerler fiyat tablosundaki `fin_*` sütunlarından okunur (`vela.data.fundamentals_pit.on_bars`; her güne sadece o gün
açıklanmış dönemlerden hesaplanmış oran). Sütun yoksa (hisse değil, veri yok) değer boştur (NaN): karşılaştırma
koşulu sağlanmaz. Parametre almazlar.
"""

import numpy as np
import pandas as pd

from vela.data.fundamentals_pit import COLUMN_PREFIX, RATIOS
from vela.indicators.registry import IndicatorDef, register


def _make(name: str):
    column = COLUMN_PREFIX + name

    def compute(prices: pd.DataFrame) -> pd.DataFrame:
        values = prices[column].astype(float) if column in prices.columns else pd.Series(np.nan, index=prices.index)
        return pd.DataFrame({name: values.to_numpy()}, index=prices.index)
    return compute


for _name, (_title, _unit) in RATIOS.items():
    register(IndicatorDef(name=_name, func=_make(_name), param_specs={}, outputs=[_name], display="panel",
                          levels=(0,) if _unit == "%" else (), title=_title))
