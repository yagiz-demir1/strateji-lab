# Gösterge Yazma Rehberi

Bu belge, Strateji Laboratuvarı'na yeni bir teknik gösterge eklentisinin nasıl ekleneceğini açıklar (G-064).

## 1. Gösterge Eklentisi Oluşturma

Yeni bir gösterge eklemek için `src/stratlab/indicators/plugins/` klasörüne yeni bir Python dosyası ekleyin (örneğin `ornek_gosterge.py`).

Gösterge fonksiyonunuz:
1. Bir `pd.DataFrame` fiyat verisi (OHLCV sütunlarını içeren) ve gösterge parametrelerini kabul etmelidir.
2. Bir `pd.DataFrame` (veya `pd.Series`) döndürmelidir.
3. `stratlab.indicators.registry.IndicatorDef` yapısı tanımlanarak `register` fonksiyonu ile kaydettirilmelidir.

## 2. Örnek Gösterge Kod Yapısı

```python
"""Örnek eklenti göstergesi."""

import pandas as pd
from stratlab.indicators.registry import IndicatorDef, register


def my_custom_indicator(prices: pd.DataFrame, window: int = 10, mult: float = 1.5) -> pd.DataFrame:
    """Örnek özel gösterge hesaplaması."""
    close = prices["close"]
    mid = close.rolling(window=window).mean()
    std = close.rolling(window=window).std()
    upper = mid + mult * std
    lower = mid - mult * std
    return pd.DataFrame({"mid": mid, "upper": upper, "lower": lower}, index=prices.index)


register(
    IndicatorDef(
        name="my_custom_indicator",
        func=my_custom_indicator,
        param_specs={
            "window": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 10},
            "mult": {"type": "float", "min": 0.1, "max": 5.0, "step": 0.1, "default": 1.5},
        },
        outputs=["mid", "upper", "lower"],
        display="fiyat",
        levels=(),
        title="Özel Gösterge",
    )
)
```

## 3. Parametre Tanımları (G-038 Biçimi)

- `type`: `"int"`, `"float"` veya `"select"`
- `min`, `max`, `step`: Sayısal parametreler için geçerli değer aralıkları.
- `default`: Varsayılan değer.
- `options`: Seçenekli parametreler için listelenecek değerler.

## 4. Grafik Görünümü (`display`)

- `"fiyat"`: Gösterge çizgileri ana fiyat grafiği üzerinde gösterilir (ör. SMA, Bollinger, Donchian).
- `"panel"`: Gösterge ayrı bir alt panelde gösterilir (ör. RSI, MACD, Stochastic).
- `levels`: Panel göstergelerinde çizilecek sabit yatay çizgi seviyeleri (ör. RSI için `(30, 70)`).
