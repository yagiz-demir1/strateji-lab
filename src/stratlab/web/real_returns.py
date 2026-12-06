"""Reel getiri (G-118): strateji ve al-tut sonucunun enflasyondan arındırılmış hâli.

Enflasyon serisi ölçüm para birimine göre seçilir (USD → ABD, TRY → Türkiye, EUR → Almanya, GBP → Birleşik Krallık
TÜFE'si; euro bölgesi yerine Almanya: DAX hisseleri ve kullanıcının yaşadığı ülke) ve **yayın tarihiyle**
hizalanır (`stratlab.data.macro.as_of`): her gün, o gün bilinen son endeks değeri kullanılır.

Reel getiri hesaplanmaz ve neden not düşülür:
- para birimi için seri tanımlı değilse ya da verisi henüz indirilmediyse;
- test, serinin ilk yayın gününden önce başlıyorsa;
- seri testin sonunu kapsamıyorsa. Son değeri ileri taşımak o günlerde enflasyonu sıfır saymak olur ve reel getiriyi
  olduğundan iyi gösterir; bu yüzden eksik veride hiç hesaplanmaz.
"""

import pandas as pd

from stratlab.data import macro
from stratlab.metrics import finite_or_none

SERIES_BY_CURRENCY = {"USD": "cpi_us", "TRY": "tufe_tr", "EUR": "cpi_de", "GBP": "cpi_uk"}
# Aylık seri: son yayından sonra bir sonraki yayın en geç ~1,5 ay içinde gelir. Bundan eski veri "bitmiş" sayılır.
MAX_STALE_DAYS = 75


def real_summary(equity: pd.Series, benchmark: pd.Series, currency: str) -> tuple[dict | None, str | None]:
    """(özet, not). Özet: `series`, `title`, `inflation`, `total_return`, `benchmark_total_return`, `last_period`.

    Hesaplanamazsa özet None olur ve not nedenini söyler. `equity` ve `benchmark` aynı tarihlerde olmalı.
    """
    name = SERIES_BY_CURRENCY.get(currency)
    if name is None:
        return None, f"Reel getiri hesaplanmadı: {currency} için enflasyon serisi tanımlı değil."
    try:
        frame = macro.load_series(name)
    except KeyError:
        return None, "Reel getiri hesaplanmadı: enflasyon verisi henüz indirilmedi."
    except ValueError as exc:
        return None, f"Reel getiri hesaplanmadı: enflasyon dosyası okunamadı ({exc})."
    if frame.empty:
        return None, "Reel getiri hesaplanmadı: enflasyon verisi boş."
    start, end = equity.index[0], equity.index[-1]
    first_published, last_published = frame["published"].min(), frame["published"].max()
    last_period = frame["period"].iloc[-1].date().isoformat()
    if start < first_published:
        return None, (f"Reel getiri hesaplanmadı: enflasyon verisi {first_published.date().isoformat()} tarihinde "
                      "başlıyor; test daha erken başlıyor.")
    if end > last_published + pd.Timedelta(days=MAX_STALE_DAYS):
        return None, (f"Reel getiri hesaplanmadı: enflasyon verisi {last_period} döneminde bitiyor; test "
                      f"{end.date().isoformat()} tarihine kadar sürüyor.")
    prices = macro.as_of(frame, equity.index)
    real = macro.real_equity(equity, prices)
    real_benchmark = macro.real_equity(benchmark, prices)
    titles = {item["name"]: item["title"] for item in macro.list_series()}
    return {
        "series": name,
        "title": titles.get(name, name),
        "last_period": last_period,
        "inflation": finite_or_none(prices.iloc[-1] / prices.iloc[0] - 1),
        "total_return": finite_or_none(real.iloc[-1] / real.iloc[0] - 1),
        "benchmark_total_return": finite_or_none(real_benchmark.iloc[-1] / real_benchmark.iloc[0] - 1),
    }, None
