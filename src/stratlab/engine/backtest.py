"""Tek varlık backtest motoru hesaplama fonksiyonları (G-044)."""

import numpy as np
import pandas as pd


def run_backtest(close: pd.Series, positions: pd.Series, cost_bps: float = 0.0) -> pd.DataFrame:
    """Tek varlık için komisyon ve spread maliyetli günlük backtest hesaplar.

    Pozisyonlar -1 (açığa satış) ile 1 (tam alım) arasında olabilir. Pozisyon değişimlerinde
    maliyet işlem büyüklüğüyle orantılı düşülür: maliyet = cost_bps / 10000 * |pozisyon_degisimi|.
    Sermaye eğrisi 1.0'dan başlar; 0. günde pozisyon alınıyorsa başlangıç maliyeti düşülür.
    """
    if cost_bps < 0:
        raise ValueError("cost_bps değeri 0'dan küçük olamaz.")

    if len(close) != len(positions):
        raise ValueError("close ve positions serilerinin uzunlukları aynı olmalıdır.")

    # G-044: Pozisyon doğrulaması
    if not positions.between(-1, 1).all() or positions.isna().any():
        raise ValueError("Pozisyonlar -1 ile 1 arasında olmalı ve NaN içermemelidir.")

    n = len(close)
    equity_values = np.zeros(n)
    current_equity = 1.0

    # 0. gün maliyeti: nakitten ilk pozisyona geçiş
    cost_rate = cost_bps / 10000.0
    current_equity *= (1.0 - cost_rate * abs(positions.iloc[0]))
    equity_values[0] = current_equity

    # Gecikmeli getiri (shifted_positions) prensibine göre döngü
    for i in range(1, n):
        # 1. Önceki günün pozisyonuyla bugünkü fiyat getirisini kazan
        price_ret = (close.iloc[i] / close.iloc[i - 1]) - 1.0
        current_equity *= (1.0 + positions.iloc[i - 1] * price_ret)

        # 2. Bugünkü pozisyon değişiminden kaynaklanan maliyeti düş
        pos_change = abs(positions.iloc[i] - positions.iloc[i - 1])
        current_equity *= (1.0 - cost_rate * pos_change)

        equity_values[i] = current_equity

    equity = pd.Series(equity_values, index=close.index)
    # Strateji getirileri (maliyetler dahil gerçek sermaye değişimi)
    strategy_returns = equity.pct_change().fillna(0.0)

    return pd.DataFrame({
        "returns": strategy_returns,
        "equity": equity
    }, index=close.index)
