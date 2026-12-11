"""Faiz, enflasyon ve reel faiz serileri gösterge olarak (11.12; dış seriler `vela.data.external`, G-135).

Böylece aynı seri grafikte alt panel olarak açılır, formülde (`faiz_try() > 40`), kural kurucuda ve strateji
kodunda (`g.reel_usd()`) kullanılır. Parametre almazlar. Her gün o gün bilinen değer yazılır: faiz karar günü
dahil, enflasyon yayın gününden itibaren (geleceğe bakılmaz). Dosya yoksa değerler boştur (NaN).
"""

import pandas as pd

from vela.data import external
from vela.indicators.registry import IndicatorDef, register

# Gösterge adı → dış seri adı. Adlar formülde geçerli Python adı olmalı (":" olamaz).
INDICATORS = {
    "faiz_try": "faiz:TRY",
    "faiz_usd": "faiz:USD",
    "faiz_eur": "faiz:EUR",
    "enflasyon_tr": "enflasyon:tufe_tr",
    "enflasyon_us": "enflasyon:cpi_us",
    "enflasyon_de": "enflasyon:cpi_de",
    "enflasyon_uk": "enflasyon:cpi_uk",
    "reel_try": "reel:TRY",
    "reel_usd": "reel:USD",
    "reel_eur": "reel:EUR",
}
_TITLES = {item["name"]: item["title"] for item in external.available()}


def _make(name: str, series: str):
    def compute(prices: pd.DataFrame) -> pd.DataFrame:
        values = external.on_bars(series, prices.index)
        return pd.DataFrame({name: values.to_numpy()}, index=prices.index)
    return compute


for _name, _series in INDICATORS.items():
    register(IndicatorDef(name=_name, func=_make(_name, _series), param_specs={}, outputs=[_name],
                          display="panel", levels=(0,) if _name.startswith("reel") else (),
                          title=_TITLES[_series]))
