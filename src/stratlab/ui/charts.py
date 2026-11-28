"""Mum grafiği ve hacim görselleştirme modülü (G-036)."""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def price_chart(prices: pd.DataFrame) -> go.Figure:
    """Temizlenmiş OHLCV verisinden üstte Candlestick, altta Bar hacim grafiği olan ortak eksenli Figure üretir."""
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.7, 0.3],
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

    # Alt panel: Hacim çubukları (Bar)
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

    # Eksen başlıkları ve ayarlar
    fig.update_layout(
        xaxis_rangeslider_visible=False,
        xaxis2_rangeslider_visible=False,
        yaxis_title="Fiyat",
        yaxis2_title="Hacim",
        margin=dict(l=10, r=10, t=30, b=10),
        height=500,
    )

    return fig
