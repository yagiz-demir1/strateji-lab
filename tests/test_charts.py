'''Mum grafiği ve hacim görselleştirme testleri (G-036).'''

import pandas as pd
import pytest

from stratlab.ui.charts import price_chart


def test_price_chart_returns_figure_with_candlestick_and_bar():
    '''price_chart fonksiyonu Candlestick ve Bar izleri içeren Plotly Figure döndürmelidir.'''
    dates = pd.date_range('2025-01-01', periods=30)
    prices = pd.DataFrame({
        'open': [100.0] * 30,
        'high': [105.0] * 30,
        'low': [95.0] * 30,
        'close': [102.0] * 30,
        'volume': [1000] * 30,
    }, index=dates)

    fig = price_chart(prices)

    assert fig is not None
    # İki satırlı (subplot) bir grafik olmalı veya içinde Candlestick ve Bar barındırmalı
    traces = fig.data
    assert len(traces) >= 2

    candlestick_trace = None
    bar_trace = None
    for t in traces:
        if t.type == 'candlestick':
            candlestick_trace = t
        elif t.type == 'bar':
            bar_trace = t

    assert candlestick_trace is not None
    assert bar_trace is not None
    assert len(candlestick_trace.x) == 30
    assert len(bar_trace.y) == 30
