"""Mum grafiği, teknik gösterge katmanları ve al/sat işaretleri görselleştirme modülü (G-036, G-037)."""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from stratlab.indicators import sma, bollinger, rsi, macd
from stratlab.strategies import STRATEGY_PARAMS


def trade_markers(positions: pd.Series) -> pd.DataFrame:
    """Pozisyon serisinden (0 veya 1) al ve sat işaret tarihlerini ve yönlerini üretir.

    Pozisyon 0'dan 1'e geçtiği gün "al", 1'den 0'a geçtiği gün "sat" sinyali oluşur.
    """
    if positions.empty:
        return pd.DataFrame(columns=["date", "side"])

    # İlk gün pozisyon 1 ise doğrudan al sinyali sayılır
    shifted = positions.shift(1).fillna(0)
    changes = positions - shifted

    markers = []
    for dt, val in changes.items():
        if val == 1 or (dt == positions.index[0] and positions.iloc[0] == 1):
            markers.append({"date": dt, "side": "al"})
        elif val == -1:
            markers.append({"date": dt, "side": "sat"})

    return pd.DataFrame(markers)


def strategy_overlays(
    strategy: str, prices: pd.DataFrame, params: dict | None = None
) -> tuple[dict[str, pd.Series], list[dict[str, pd.Series]]]:
    """Seçilen stratejiye ve parametrelere göre üst grafik çizgilerini ve alt panelleri hesaplar.

    params verilmezse STRATEGY_PARAMS'taki varsayılanlar kullanılır; çizgi adları parametreyi gösterir
    (ör. varsayılanla "SMA 50" ve "SMA 200").
    """
    close = prices["close"]
    params = {**STRATEGY_PARAMS.get(strategy, {}), **(params or {})}
    overlays = {}
    panels = []

    if strategy == "ma_crossover":
        fast_p = params.get("fast", 50)
        slow_p = params.get("slow", 200)
        overlays[f"SMA {fast_p}"] = sma(close, window=fast_p)
        overlays[f"SMA {slow_p}"] = sma(close, window=slow_p)
    elif strategy == "bollinger_breakout":
        window = params.get("window", 20)
        k = params.get("k", 2.0)
        bands = bollinger(close, window=window, k=k)
        overlays["Üst Bant"] = bands["upper"]
        overlays["Orta Bant"] = bands["mid"]
        overlays["Alt Bant"] = bands["lower"]
    elif strategy == "rsi_reversion":
        window = params.get("window", 14)
        low_val = params.get("low", 30.0)
        high_val = params.get("high", 70.0)
        rsi_series = rsi(close, window=window)
        panels.append({
            "name": "RSI",
            "series": rsi_series,
            "lines": [("Aşırı Alım", high_val, "red"), ("Aşırı Satım", low_val, "green")],
        })
    elif strategy == "macd":
        fast = params.get("fast", 12)
        slow = params.get("slow", 26)
        signal = params.get("signal", 9)
        macd_df = macd(close, fast=fast, slow=slow, signal=signal)
        panels.append({
            "name": "MACD",
            "traces": [
                {"name": "MACD", "series": macd_df["macd"], "color": "blue"},
                {"name": "Sinyal", "series": macd_df["signal"], "color": "orange"},
            ],
            "histogram": macd_df["hist"],
        })
    elif strategy == "momentum_12_1":
        pass

    return overlays, panels


def price_chart(
    prices: pd.DataFrame,
    overlays: dict[str, pd.Series] | None = None,
    panels: list[dict] | None = None,
    markers: pd.DataFrame | None = None,
) -> go.Figure:
    """Temizlenmiş OHLCV verisini, gösterge çizgilerini, alt panelleri ve al/sat işaretlerini çizer."""
    panels = panels or []
    n_panels = len(panels)
    total_rows = 2 + n_panels

    # Yükseklik paylaşımları: Üst mum grafiği %50, Hacim %20, Alt paneller kalanı paylaşır
    row_heights = [0.5, 0.2] + [0.3 / max(1, n_panels)] * n_panels

    fig = make_subplots(
        rows=total_rows,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=row_heights,
    )

    # Üst panel: Mum grafiği (Candlestick)
    fig.add_trace(
        go.Candlestick(
            x=prices.index,
            open=prices["open"],
            high=prices["high"],
            low=prices["low"],
            close=prices["close"],
            name="Fiyat",
        ),
        row=1,
        col=1,
    )

    # Üst panele eklenecek gösterge çizgileri (Overlay)
    if overlays:
        for name, series in overlays.items():
            fig.add_trace(
                go.Scatter(
                    x=series.index,
                    y=series,
                    mode="lines",
                    name=name,
                    line=dict(width=1.5),
                ),
                row=1,
                col=1,
            )

    # Al / Sat işaretleri (Fiyat paneline eklenir)
    if markers is not None and not markers.empty:
        al_df = markers[markers["side"] == "al"]
        sat_df = markers[markers["side"] == "sat"]

        if not al_df.empty:
            al_y = prices.loc[al_df["date"], "low"] * 0.98 if "low" in prices else prices.loc[al_df["date"], "close"] * 0.98
            fig.add_trace(
                go.Scatter(
                    x=al_df["date"],
                    y=al_y,
                    mode="markers",
                    name="Al",
                    marker=dict(symbol="triangle-up", size=12, color="green"),
                ),
                row=1,
                col=1,
            )

        if not sat_df.empty:
            sat_y = prices.loc[sat_df["date"], "high"] * 1.02 if "high" in prices else prices.loc[sat_df["date"], "close"] * 1.02
            fig.add_trace(
                go.Scatter(
                    x=sat_df["date"],
                    y=sat_y,
                    mode="markers",
                    name="Sat",
                    marker=dict(symbol="triangle-down", size=12, color="red"),
                ),
                row=1,
                col=1,
            )

    # 2. panel: Hacim çubukları (Bar)
    fig.add_trace(
        go.Bar(
            x=prices.index,
            y=prices["volume"],
            name="Hacim",
            showlegend=False,
        ),
        row=2,
        col=1,
    )

    # Alt paneller (RSI, MACD vb.)
    for idx, panel in enumerate(panels, start=3):
        p_name = panel.get("name", "Panel")
        if "series" in panel:
            s = panel["series"]
            fig.add_trace(
                go.Scatter(x=s.index, y=s, mode="lines", name=p_name),
                row=idx,
                col=1,
            )
            for line_label, val, col_c in panel.get("lines", []):
                fig.add_trace(
                    go.Scatter(
                        x=prices.index,
                        y=[val] * len(prices),
                        mode="lines",
                        name=line_label,
                        line=dict(dash="dash", color=col_c),
                        showlegend=False,
                    ),
                    row=idx,
                    col=1,
                )
        elif "traces" in panel:
            for t_info in panel["traces"]:
                ts = t_info["series"]
                fig.add_trace(
                    go.Scatter(x=ts.index, y=ts, mode="lines", name=t_info["name"], line=dict(color=t_info.get("color"))),
                    row=idx,
                    col=1,
                )
            if "histogram" in panel:
                hist = panel["histogram"]
                fig.add_trace(
                    go.Bar(x=hist.index, y=hist, name="Histogram", showlegend=False),
                    row=idx,
                    col=1,
                )

    # Eksen başlıkları ve ayarlar
    layout_updates = {
        "xaxis_rangeslider_visible": False,
        "yaxis_title": "Fiyat",
        "yaxis2_title": "Hacim",
        "margin": dict(l=10, r=10, t=30, b=10),
        "height": 300 + total_rows * 150,
    }
    for i in range(2, total_rows + 1):
        layout_updates[f"xaxis{i}_rangeslider_visible"] = False

    fig.update_layout(**layout_updates)
    return fig
