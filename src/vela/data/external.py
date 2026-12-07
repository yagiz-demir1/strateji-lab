"""Dış serileri (faiz, enflasyon, reel faiz) mum tarihlerine oturtma modülü (G-135)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from vela.data.macro import load_series
from vela.data.rates import load_rates

REEL_MAP = {
    "TRY": "tufe_tr",
    "EUR": "cpi_de",
    "USD": "cpi_us",
}

_CATALOG = [
    {"name": "faiz:TRY", "title": "TCMB Politika Faizi", "unit": "%"},
    {"name": "faiz:EUR", "title": "ECB Mevduat Faizi", "unit": "%"},
    {"name": "faiz:USD", "title": "Fed Fon Oranı", "unit": "%"},
    {"name": "enflasyon:tufe_tr", "title": "Türkiye TÜFE (Yıllık %)", "unit": "%"},
    {"name": "enflasyon:cpi_us", "title": "ABD TÜFE (Yıllık %)", "unit": "%"},
    {"name": "enflasyon:cpi_de", "title": "Almanya TÜFE (Yıllık %)", "unit": "%"},
    {"name": "enflasyon:cpi_uk", "title": "Birleşik Krallık TÜFE (Yıllık %)", "unit": "%"},
    {"name": "reel:TRY", "title": "Türkiye Reel Faiz", "unit": "%"},
    {"name": "reel:EUR", "title": "Almanya Reel Faiz", "unit": "%"},
    {"name": "reel:USD", "title": "ABD Reel Faiz", "unit": "%"},
]


def available() -> list[dict[str, str]]:
    """Mevcut dış serilerin listesini döndürür."""
    return [dict(item) for item in _CATALOG]


def on_bars(
    name: str,
    index: pd.DatetimeIndex,
    rates_dir: str | None = None,
    macro_dir: str | None = None,
) -> pd.Series:
    """Dış seriyi verilen mum tarihlerine (geleceğe bakmadan) oturtur."""
    valid_names = {item["name"] for item in _CATALOG}
    if name not in valid_names:
        raise ValueError(f"Bilinmeyen dış seri adı: {name}")

    index = pd.DatetimeIndex(index)
    if len(index) == 0:
        return pd.Series(dtype=np.float64, index=index, name=name)

    category, key = name.split(":", 1)

    if category == "faiz":
        return _handle_faiz(key, index, rates_dir, name)
    if category == "enflasyon":
        return _handle_enflasyon(key, index, macro_dir, name)
    if category == "reel":
        return _handle_reel(key, index, rates_dir, macro_dir, name)

    raise ValueError(f"Bilinmeyen dış seri adı: {name}")


def _handle_faiz(
    currency: str,
    index: pd.DatetimeIndex,
    rates_dir: str | None,
    name: str,
) -> pd.Series:
    try:
        rates = load_rates(currency, rates_dir=rates_dir)
    except Exception:
        rates = pd.Series(dtype=float)

    res = np.full(len(index), np.nan, dtype=np.float64)
    if rates.empty:
        return pd.Series(res, index=index, dtype=np.float64, name=name)

    norm_index = index.tz_localize(None) if index.tz is not None else index
    norm_index = norm_index.normalize()

    rate_dates = pd.DatetimeIndex(rates.index)
    rate_dates = rate_dates.tz_localize(None) if rate_dates.tz is not None else rate_dates
    rate_dates = rate_dates.normalize()
    rate_values = rates.to_numpy(dtype=float)

    pos = rate_dates.searchsorted(norm_index, side="right") - 1
    valid_mask = pos >= 0
    if np.any(valid_mask):
        res[valid_mask] = rate_values[pos[valid_mask]]

    return pd.Series(res, index=index, dtype=np.float64, name=name)


def _handle_enflasyon(
    key: str,
    index: pd.DatetimeIndex,
    macro_dir: str | None,
    name: str,
) -> pd.Series:
    try:
        df = load_series(key, macro_dir=macro_dir)
    except (KeyError, ValueError, FileNotFoundError):
        return pd.Series(np.nan, index=index, dtype=np.float64, name=name)

    if df.empty:
        return pd.Series(np.nan, index=index, dtype=np.float64, name=name)

    df = df.copy()
    df_prev = df[["period", "value"]].copy()
    df_prev["period"] = df_prev["period"] + pd.DateOffset(months=12)
    df_prev = df_prev.rename(columns={"value": "prev_value"})

    df_yoy = pd.merge(df, df_prev, on="period", how="left")
    prev_vals = df_yoy["prev_value"].to_numpy(dtype=float)
    curr_vals = df_yoy["value"].to_numpy(dtype=float)

    yoy_vals = np.where(
        ~np.isnan(prev_vals) & (prev_vals > 0),
        (curr_vals / prev_vals - 1.0) * 100.0,
        np.nan,
    )
    df_yoy["yoy"] = yoy_vals

    norm_index = index.tz_localize(None) if index.tz is not None else index
    norm_index = norm_index.normalize()

    pub_dates = pd.to_datetime(df_yoy["published"]).dt.tz_localize(None).dt.normalize()
    period_dates = pd.to_datetime(df_yoy["period"]).dt.tz_localize(None).dt.normalize()
    yoy_arr = df_yoy["yoy"].to_numpy(dtype=float)

    res = np.full(len(norm_index), np.nan, dtype=np.float64)
    for i, current_day in enumerate(norm_index):
        mask = (pub_dates <= current_day).to_numpy()
        if np.any(mask):
            valid_periods = period_dates[mask].to_numpy()
            valid_yoy = yoy_arr[mask]
            max_p_idx = np.argmax(valid_periods)
            res[i] = valid_yoy[max_p_idx]

    return pd.Series(res, index=index, dtype=np.float64, name=name)


def _handle_reel(
    currency: str,
    index: pd.DatetimeIndex,
    rates_dir: str | None,
    macro_dir: str | None,
    name: str,
) -> pd.Series:
    if currency not in REEL_MAP:
        raise ValueError(f"Bilinmeyen dış seri adı: {name}")

    f_seri = _handle_faiz(currency, index, rates_dir, f"faiz:{currency}")
    e_key = REEL_MAP[currency]
    e_seri = _handle_enflasyon(e_key, index, macro_dir, f"enflasyon:{e_key}")

    f_vals = f_seri.to_numpy(dtype=float)
    e_vals = e_seri.to_numpy(dtype=float)

    reel_vals = np.where(
        np.isnan(f_vals) | np.isnan(e_vals),
        np.nan,
        ((1.0 + f_vals / 100.0) / (1.0 + e_vals / 100.0) - 1.0) * 100.0,
    )

    return pd.Series(reel_vals, index=index, dtype=np.float64, name=name)
