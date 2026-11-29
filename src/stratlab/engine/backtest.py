"""Tek varlık backtest motoru hesaplama fonksiyonları (G-044, G-051)."""

import numpy as np
import pandas as pd


def run_backtest(
    close: pd.Series,
    positions: pd.Series,
    cost_bps: float = 0.0,
    cash_returns: pd.Series | None = None,
) -> pd.DataFrame:
    """Tek varlık için komisyon, spread ve nakit getirili günlük backtest hesaplar.

    Pozisyonlar -1 (açığa satış) ile 1 (tam alım) arasında olabilir. Pozisyonun kullanılmayan
    kısmı (1 - |p|) nakit kabul edilir ve varsa cash_returns oranında getiri kazanır.
    Maliyet = cost_bps / 10000 * |pozisyon_degisimi|.
    Sermaye eğrisi 1.0'dan başlar; 0. günde pozisyon alınıyorsa başlangıç maliyeti düşülür.
    """
    if cost_bps < 0:
        raise ValueError("cost_bps değeri 0'dan küçük olamaz.")

    if len(close) != len(positions) or (cash_returns is not None and len(cash_returns) != len(close)):
        raise ValueError("close, positions ve cash_returns uzunlukları aynı olmalıdır.")
    if cash_returns is not None:
        # Nakit getirisi konumla (sırayla) kullanılır; tarihleri farklı bir seri sessizce kaymasın.
        if not cash_returns.index.equals(close.index):
            raise ValueError("cash_returns ile close aynı tarihlere sahip olmalıdır.")
        if cash_returns.isna().any():
            raise ValueError("cash_returns NaN içermemelidir.")

    # G-044: Pozisyon doğrulaması
    if not positions.between(-1, 1).all() or positions.isna().any():
        raise ValueError("Pozisyonlar -1 ile 1 arasında olmalı ve NaN içermemelidir.")

    n = len(close)
    close_v = close.to_numpy(dtype=float)
    pos_v = positions.to_numpy(dtype=float)
    cost_rate = cost_bps / 10000.0

    # Her gün iki çarpan: (1) önceki günün pozisyonuyla bugünkü fiyat ve nakit getirisi,
    # (2) bugünkü pozisyon değişiminin maliyeti.
    factors = np.empty(2 * n - 1)
    factors[0] = 1.0 - cost_rate * abs(pos_v[0])  # 0. gün: nakitten ilk pozisyona geçiş maliyeti
    price_ret = close_v[1:] / close_v[:-1] - 1.0
    if cash_returns is None:
        factors[1::2] = 1.0 + pos_v[:-1] * price_ret
    else:
        # G-051: pozisyonun fiyat getirisi + kullanılmayan kısmın (1 − |p|) nakit getirisi
        cash_v = cash_returns.to_numpy(dtype=float)[1:]
        factors[1::2] = 1.0 + pos_v[:-1] * price_ret + (1.0 - np.abs(pos_v[:-1])) * cash_v
    factors[2::2] = 1.0 - cost_rate * np.abs(pos_v[1:] - pos_v[:-1])
    equity_values = np.cumprod(factors)[0::2]

    equity = pd.Series(equity_values, index=close.index)
    # Strateji getirileri (maliyetler dahil gerçek sermaye değişimi)
    strategy_returns = equity.pct_change().fillna(0.0)

    return pd.DataFrame({
        "returns": strategy_returns,
        "equity": equity
    }, index=close.index)
