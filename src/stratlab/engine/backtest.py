"""Tek varlık backtest motoru hesaplama fonksiyonları (G-044, G-051, G-056, G-057)."""

import numpy as np
import pandas as pd


def run_backtest(
    close: pd.Series,
    positions: pd.Series,
    cost_bps: float = 0.0,
    cash_returns: pd.Series | None = None,
    open_prices: pd.Series | None = None,
    execution: str = "close",
    borrow_bps: float = 0.0,
) -> pd.DataFrame:
    """Tek varlık için komisyon, spread, nakit getirisi ve ödünç maliyetiyle backtest hesaplar.

    Pozisyonlar -1 (açığa satış) ile 1 (tam alım) arasında olabilir. Pozisyonun kullanılmayan
    kısmı (1 - |p|) nakit kabul edilir ve varsa cash_returns oranında getiri kazanır.
    Açık pozisyonlar (p < 0) yıllık borrow_bps üzerinden takvim günü bazında ödünç maliyeti öder.
    Maliyet = cost_bps / 10000 * |pozisyon_degisimi|.

    Yöntemler (execution):
    - "close" (varsayılan): Sinyal ve işlem aynı günün kapanış fiyatından yapılır.
    - "next_open": Sinyal kapanışta oluşur, işlem ertesi günün açılış fiyatından yapılır.
    """
    if cost_bps < 0:
        raise ValueError("cost_bps değeri 0'dan küçük olamaz.")
    if borrow_bps < 0:
        raise ValueError("borrow_bps değeri 0'dan küçük olamaz.")

    if len(close) != len(positions) or (cash_returns is not None and len(cash_returns) != len(close)):
        raise ValueError("close, positions ve cash_returns uzunlukları aynı olmalıdır.")

    if cash_returns is not None:
        if not cash_returns.index.equals(close.index):
            raise ValueError("cash_returns ile close aynı tarihlere sahip olmalıdır.")
        if cash_returns.isna().any():
            raise ValueError("cash_returns NaN içermemelidir.")

    if not positions.between(-1, 1).all() or positions.isna().any():
        raise ValueError("Pozisyonlar -1 ile 1 arasında olmalı ve NaN içermemelidir.")

    n = len(close)
    cost_rate = cost_bps / 10000.0
    borrow_daily = borrow_bps / 10000.0 / 365.0

    # Takvim günü farkları (gün i ile i-1 arası)
    if n > 1:
        days = np.diff(close.index.to_numpy().astype("datetime64[D]")).astype(float)
    else:
        days = np.array([])

    if execution == "close":
        close_v = close.to_numpy(dtype=float)
        pos_v = positions.to_numpy(dtype=float)

        factors = np.empty(2 * n - 1)
        factors[0] = 1.0 - cost_rate * abs(pos_v[0])

        price_ret = close_v[1:] / close_v[:-1] - 1.0
        # Holding factor: fiyat getirisi + nakit getirisi - ödünç maliyeti
        # Gün i'deki holding, gün i-1'deki pozisyonu (pos_v[:-1]) taşır.
        h_factor = 1.0 + pos_v[:-1] * price_ret
        if cash_returns is not None:
            cash_v = cash_returns.to_numpy(dtype=float)[1:]
            h_factor += (1.0 - np.abs(pos_v[:-1])) * cash_v

        if borrow_bps > 0:
            short_amount = np.maximum(-pos_v[:-1], 0.0)
            h_factor -= short_amount * borrow_daily * days

        factors[1::2] = h_factor
        factors[2::2] = 1.0 - cost_rate * np.abs(pos_v[1:] - pos_v[:-1])
        equity_values = np.cumprod(factors)[0::2]

    elif execution == "next_open":
        if open_prices is None:
            raise ValueError("execution='next_open' için open_prices verilmelidir.")
        if not open_prices.index.equals(close.index):
            raise ValueError("open_prices ile close aynı tarihlere sahip olmalıdır.")
        if open_prices.isna().any():
            raise ValueError("open_prices NaN içermemelidir.")
        if (open_prices <= 0).any():
            raise ValueError("open_prices değerleri pozitif olmalıdır.")

        close_v = close.to_numpy(dtype=float)
        open_v = open_prices.to_numpy(dtype=float)
        pos_v = positions.to_numpy(dtype=float)
        nakit_v = cash_returns.to_numpy(dtype=float) if cash_returns is not None else np.zeros(n)

        day_factors = np.ones(n)
        if n > 1:
            prev_pos = np.concatenate(([0.0], pos_v[:-1]))
            pprev_pos = np.concatenate(([0.0, 0.0], pos_v[:-2]))

            ov_ret = open_v[1:] / close_v[:-1] - 1.0
            id_ret = close_v[1:] / open_v[1:] - 1.0

            overnight = 1.0 + pprev_pos[1:] * ov_ret
            cost = 1.0 - cost_rate * np.abs(prev_pos[1:] - pprev_pos[1:])
            intraday = 1.0 + prev_pos[1:] * id_ret + (1.0 - np.abs(prev_pos[1:])) * nakit_v[1:]

            day_factors[1:] = overnight * cost * intraday
            if borrow_bps > 0:
                short_amount = np.maximum(-prev_pos[1:], 0.0)
                day_factors[1:] *= (1.0 - short_amount * borrow_daily * days)

        equity_values = np.cumprod(day_factors)

    else:
        raise ValueError(f"Bilinmeyen execution yöntemi: {execution}")

    equity = pd.Series(equity_values, index=close.index)
    strategy_returns = equity.pct_change().fillna(0.0)

    return pd.DataFrame({"returns": strategy_returns, "equity": equity}, index=close.index)
