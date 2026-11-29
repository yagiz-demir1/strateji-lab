"""Döviz çevirimi modülü (data/fx.py) birim testleri (G-058)."""

import numpy as np
import pandas as pd
import pytest
from stratlab.data import fx
from stratlab.ui.logic import run_selected

DAYS = pd.bdate_range("2024-01-01", periods=30, name="date")
START, END = "2024-01-01", "2024-02-15"


def ohlcv(close, index=DAYS, open_=None):
    close = pd.Series(close, index=index, dtype=float)
    opens = close if open_ is None else pd.Series(open_, index=index, dtype=float)
    return pd.DataFrame(
        {
            "open": opens,
            "high": np.maximum(opens, close),
            "low": np.minimum(opens, close),
            "close": close,
            "volume": 1000.0,
        },
        index=index,
    )


def make_source(data):
    def source(ticker, start, end):
        if ticker not in data:
            raise ValueError(f"Bilinmeyen ticker: {ticker}")
        frame = data[ticker]
        return frame[(frame.index >= pd.Timestamp(start)) & (frame.index < pd.Timestamp(end))]

    return source


def test_fx_tickers_dict():
    assert fx.FX_TICKERS == {"TRY": "TRY=X", "EUR": "EURUSD=X"}


def test_usd_per_unit_usd(tmp_path):
    series = fx.usd_per_unit("USD", DAYS, START, END, cache_dir=tmp_path)
    assert (series == 1.0).all()
    assert series.index.equals(DAYS)


def test_to_usd_conversion(tmp_path):
    usdtry = np.full(len(DAYS), 20.0)
    source = make_source({"TRY=X": ohlcv(usdtry)})
    close = pd.Series(np.full(len(DAYS), 100.0), index=DAYS)
    converted = fx.to_usd(close, "TRY", START, END, source=source, cache_dir=tmp_path)
    np.testing.assert_allclose(converted.to_numpy(), np.full(len(DAYS), 5.0))


def test_missing_start_fx_raises(tmp_path):
    usdtry = np.full(len(DAYS), 20.0)
    late_fx = ohlcv(usdtry).iloc[5:]
    source = make_source({"TRY=X": late_fx})
    with pytest.raises(ValueError):
        fx.usd_per_unit("TRY", DAYS, START, END, source=source, cache_dir=tmp_path)


def test_unknown_currency_raises(tmp_path):
    with pytest.raises(ValueError):
        fx.usd_per_unit("GBP", DAYS, START, END, cache_dir=tmp_path)


def test_run_selected_base_currency_usd(tmp_path):
    usdtry = np.linspace(10.0, 20.0, len(DAYS))
    source = make_source({"DENEME.IS": ohlcv(np.full(len(DAYS), 100.0)), "TRY=X": ohlcv(usdtry)})
    result = run_selected(
        "DENEME.IS",
        "macd",
        START,
        END,
        0.0,
        source=source,
        cache_dir=str(tmp_path),
        base_currency="USD",
    )
    assert result["base_currency"] == "USD"
    assert result["cash_currency"] == "USD"
    assert result["bench_equity"].iloc[-1] / result["bench_equity"].iloc[0] == pytest.approx(0.5, rel=1e-9)


def test_unknown_base_currency_raises(tmp_path):
    """İnceleme (Claude, 29.11): yanlış yazılmış para birimi sessizce yerel sayılıyordu."""
    source = make_source({"DENEME": ohlcv(np.linspace(100, 110, len(DAYS)))})
    with pytest.raises(ValueError):
        run_selected("DENEME", "macd", START, END, 0.0, source=source, cache_dir=str(tmp_path), base_currency="usd")


def test_hit_rate_is_measured_in_usd(tmp_path):
    """TL'de yükselen ama kur daha hızlı yükseldiği için USD'de düşen varlıkta uzun işlemler USD'de kaybettirir."""
    from stratlab.metrics.trades import hit_rate

    local = np.linspace(100, 120, len(DAYS))          # TL'de +%20
    usdtry = np.linspace(10, 15, len(DAYS))           # kur +%50 → USD'de düşüş
    data = {"DENEME.IS": ohlcv(local), "TRY=X": ohlcv(usdtry)}
    result = run_selected("DENEME.IS", "macd", START, END, 0.0, source=make_source(data), cache_dir=str(tmp_path),
                          base_currency="USD")
    usd_close = pd.Series(local / usdtry, index=DAYS)
    assert result["metrics"]["İsabet Oranı"] == hit_rate(usd_close, result["positions"])

