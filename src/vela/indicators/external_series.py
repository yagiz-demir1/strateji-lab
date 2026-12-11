"""Faiz, enflasyon, reel faiz ve makro seriler (G-352: işsizlik, büyüme, iş/tüketici güveni) gösterge olarak (11.12; dış seriler `vela.data.external`, G-135).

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
# G-352: makro seriler (grafikte "Makro" grubu); ad `<tür>_<ülke>`, ör. `issizlik_tr()`, `buyume_us()`.
MACRO_INDICATORS = {f"{kind}_{c}": f"{kind}:{c}" for kind in external.MACRO_KINDS for c in external.COUNTRY_TITLES}
INDICATORS.update(MACRO_INDICATORS)
_TITLES = {item["name"]: item["title"] for item in external.available()}


def _make(name: str, series: str):
    def compute(prices: pd.DataFrame) -> pd.DataFrame:
        values = external.on_bars(series, prices.index)
        return pd.DataFrame({name: values.to_numpy()}, index=prices.index)
    return compute


def _levels(name: str) -> tuple:
    if name.startswith(("reel", "buyume")):
        return (0,)
    if "guveni" in name:
        return (100,)  # OECD güven endeksi: 100 = uzun dönem ortalaması
    return ()


for _name, _series in INDICATORS.items():
    register(IndicatorDef(name=_name, func=_make(_name, _series), param_specs={}, outputs=[_name],
                          display="panel", levels=_levels(_name),
                          title=_TITLES[_series]))
