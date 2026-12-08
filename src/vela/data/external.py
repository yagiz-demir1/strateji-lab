"""Dış verileri (faiz, enflasyon, reel faiz) mum tarihlerine hizalama (G-135)."""

import numpy as np
import pandas as pd
from vela.data.rates import load_rates
from vela.data.macro import load_series, as_of

def available() -> list[dict]:
    """Mevcut dış veri serilerinin listesini d&ouml;nd&uuml;r&uuml;r.

    Her s&ouml;zl&uuml;k 'name', 'title' ve 'unit' anahtarlarını i&ccedil;erir.
    """
    return [
        {"name": "faiz:TRY", "title": "TCMB Politika Faizi", "unit": "%"},
        {"name": "faiz:EUR", "title": "ECB Mevduat Faizi", "unit": "%"},
        {"name": "faiz:USD", "title": "Fed Fon Oranı", "unit": "%"},
        {"name": "enflasyon:tufe_tr", "title": "T&uuml;rkiye T&Uuml;FE (Yıllık %)", "unit": "%"},
        {"name": "enflasyon:cpi_us", "title": "ABD T&Uuml;FE (Yıllık %)", "unit": "%"},
        {"name": "enflasyon:cpi_de", "title": "Almanya T&Uuml;FE (Yıllık %)", "unit": "%"},
        {"name": "enflasyon:cpi_uk", "title": "İngiltere T&Uuml;FE (Yıllık %)", "unit": "%"},
        {"name": "reel:TRY", "title": "T&uuml;rkiye Reel Faiz", "unit": "%"},
        {"name": "reel:EUR", "title": "Euro B&ouml;lgesi Reel Faiz", "unit": "%"},
        {"name": "reel:USD", "title": "ABD Reel Faiz", "unit": "%"},
    ]

def _get_interest_rate(currency: str, index: pd.DatetimeIndex, rates_dir=None) -> pd.Series:
    """Para birimine g&ouml;re politika faizini verilere hizalar (karar g&uuml;n&uuml; dahil)."""
    rates = load_rates(currency, rates_dir=rates_dir)
    if rates.empty:
        return pd.Series(np.nan, index=index, dtype=np.float64, name=f"faiz:{currency}")

    # Faiz verisini as_of uyumlu hale getir (period=published=karar_tarihi)
    df = pd.DataFrame({
        "period": rates.index,
        "value": rates.values.astype(float),
        "published": rates.index
    })
    res = as_of(df, index)
    res.name = f"faiz:{currency}"
    return res.astype(np.float64)

def _get_inflation_rate(series_name: str, index: pd.DatetimeIndex, macro_dir=None) -> pd.Series:
    """Makro seriden yıllık enflasyonu (YoY) hesaplar ve yayın tarihine g&ouml;re hizalar."""
    try:
        df = load_series(series_name, macro_dir=macro_dir)
    except (KeyError, ValueError):
        return pd.Series(np.nan, index=index, dtype=np.float64, name=f"enflasyon:{series_name}")

    if df.empty:
        return pd.Series(np.nan, index=index, dtype=np.float64, name=f"enflasyon:{series_name}")

    # D&ouml;nemlere g&ouml;re değeri haritala
    p2v = {pd.Timestamp(p): v for p, v in zip(df["period"], df["value"])}
    yoy_records = []

    for _, row in df.iterrows():
        period = pd.Timestamp(row["period"])
        # 12 ay &ouml;nceki d&ouml;nemi bul (YoY hesabı i&ccedil;in)
        prev_p = period - pd.DateOffset(months=12)
        v_prev = p2v.get(prev_p)
        if v_prev is not None and v_prev &gt; 0:
            v_curr = row["value"]
            yoy = (v_curr / v_prev - 1.0) * 100.0
            yoy_records.append({
                "period": period,
                "published": pd.Timestamp(row["published"]),
                "value": yoy
            })

    if not yoy_records:
        return pd.Series(np.nan, index=index, dtype=np.float64, name=f"enflasyon:{series_name}")

    yoy_df = pd.DataFrame(yoy_records)
    res = as_of(yoy_df, index)
    res.name = f"enflasyon:{series_name}"
    return res.astype(np.float64)

def on_bars(name: str, index: pd.DatetimeIndex | list, rates_dir=None, macro_dir=None) -> pd.Series:
    """Verilen dış seriyi mum tarihlerine oturtur.

    Adlar: 'faiz:&lt;PARA&gt;', 'enflasyon:&lt;seri&gt;' veya 'reel:&lt;PARA&gt;'.
    index boşsa boş seri d&ouml;ner. Bilinmeyen ad ValueError fırlatđr.
    """
    idx = pd.DatetimeIndex(index)
    if len(idx) == 0:
        return pd.Series(dtype=np.float64, index=idx, name=name)

    if ":" not in name:
        raise ValueError(name)

    category, key = name.split(":", 1)

    if category == "faiz":
        if key not in ("TRY", "EUR", "USD"):
            raise ValueError(name)
        return _get_interest_rate(key, idx, rates_dir=rates_dir)

    if category == "enflasyon":
        valid_enfl = ("tufe_tr", "cpi_us", "cpi_de", "cpi_uk")
        if key not in valid_enfl:
            raise ValueError(name)
        return _get_inflation_rate(key, idx, macro_dir=macro_dir)

    if category == "reel":
        mapping = {
            "TRY": ("TRY", "tufe_tr"),
            "EUR": ("EUR", "cpi_de"),
            "USD": ("USD", "cpi_us")
        }
        if key not in mapping:
            raise ValueError(name)

        curr, enfl_key = mapping[key]
        f = _get_interest_rate(curr, idx, rates_dir=rates_dir)
        e = _get_inflation_rate(enfl_key, idx, macro_dir=macro_dir)

        # Fisher denklemi: ((1 + r/100) / (1 + i/100) - 1) * 100
        f_vals = f.to_numpy(dtype=np.float64)
        e_vals = e.to_numpy(dtype=np.float64)
        res_values = ((1.0 + f_vals / 100.0) / (1.0 + e_vals / 100.0) - 1.0) * 100.0
        return pd.Series(res_values, index=idx, dtype=np.float64, name=name)

    raise ValueError(name)
