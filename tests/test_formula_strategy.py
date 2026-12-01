"""Formñlle strateji testleri (G-069)."""

import json
import sqlite3

import numpy as np
import pandas as pd
import pytest

import stratlab.strategies  # noqa: F401
from stratlab.experiments.runner import run_experiment
from stratlab.strategies import registry
from stratlab.ui.logic import run_selected


def _make_frame(close_values, start="2024-01-01"):
    idx = pd.bdate_range(start, periods=len(close_values), name="date")
    s = pd.Series(close_values, index=idx, dtype=float)
    return pd.DataFrame({"open": s, "high": s, "low": s, "close": s, "volume": 1000.0})


def test_formula_strategy_registered():
    """'formul' adlı stratejinin kayıt sisteminde yer aldığ ını doğ rular."""
    assert "formul" in registry.names()


def test_formula_six_day_example_hand_calculated():
    """Elle hesaplanmış 6 günlük örnekle uzun ve kısa yönlü pozisyonları test eder."""
    prices = _make_frame([10, 12, 11, 13, 9, 14])
    # giriş: kapanış > 11.5 (gün 1, 3, 5); çıkış: kapanış < 10 (gün 4)
    func = registry.get("formul").func
    long_res = func(prices, giris="close > 11.5", cikis="close < 10", yon="uzun")
    assert long_res.tolist() == [0, 1, 1, 1, 0, 1]

    short_res = func(prices, giris="close > 11.5", cikis="close < 10", yon="kisa")
    assert short_res.tolist() == [0, -1, -1, -1, 0, -1]


def test_formula_entry_takes_priority_over_exit():
    """Giriş ve çıkış aynı gün True olduğ unda giriş in öncelikli olduğ unu test eder."""
    prices = _make_frame([10, 12, 11, 13])
    func = registry.get("formul").func
    res = func(prices, giris="close > 0", cikis="close > 0")
    assert res.tolist() == [1, 1, 1, 1]


@pytest.mark.parametrize(
    "bad_params",
    [
        {"giris": "close + 1", "cikis": "close < 10"},  # mantıksal değ il
        {"giris": "close > 10", "cikis": "sma(close, 2)"},  # mantıksal değ il
        {"giris": "close[0] > 1", "cikis": "close < 10"},  # hatalı sözdizimi
        {"giris": "shift(close, -1) > close", "cikis": "close < 10"},  # geleceğ e bakma
        {"giris": "close > 10", "cikis": "close < 10", "yon": "ters"},  # geçersiz yön
    ],
)
def test_invalid_formula_raises_value_error(bad_params):
    """Hatalı ve mantıksal olmayan formüllerin ValueError yükselttiğ ini doğ rular."""
    prices = _make_frame([10, 12, 11, 13])
    with pytest.raises(ValueError):
        registry.get("formul").func(prices, **bad_params)


def test_run_selected_with_formula_strategy(tmp_path):
    """run_selected üzerinden formñl stratejisinin baş arıyla çalış tığ ını doğ rular."""
    prices = _make_frame([10, 12, 11, 13, 9, 14, 15, 12, 8, 11])
    res = run_selected(
        ticker="ORNEK",
        strategy="formul",
        start="2024-01-01",
        end="2024-01-15",
        cost_bps=0.0,
        source=lambda t, s, e: prices,
        cache_dir=str(tmp_path),
        params={"giris": "close > 11.5", "cikis": "close < 10"},
    )
    expected = registry.get("formul").func(prices, giris="close > 11.5", cikis="close < 10")
    assert res["positions"].tolist() == expected.tolist()
    assert "metrics" in res


def test_experiment_runner_records_formula_params(tmp_path):
    """Deney motorunun formñl stratejisi parametrelerini veritabanına kaydettiğ ini doğ rular."""
    rng = np.random.default_rng(42)
    n = 1600
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.015, n)))
    prices = _make_frame(close, start="2018-01-01")

    giris = "crosses_above(close, sma(close, 20))"
    cikis = "close < sma(close, 20)"
    spec = {
        "asset": "ORNEK",
        "strategy": {"name": "formul", "params": {"giris": giris, "cikis": cikis}},
        "start": "2018-01-01",
        "end": "2024-02-01",
        "cost_bps": 5.0,
    }
    db = str(tmp_path / "sonuclar.sqlite")
    result = run_experiment(
        spec,
        db,
        source=lambda t, s, e: prices[(prices.index >= s) & (prices.index < e)],
        cache_dir=str(tmp_path / "cache"),
    )
    assert result["spec"]["strategy"]["params"] == {"giris": giris, "cikis": cikis}
    with sqlite3.connect(db) as conn:
        params_list = [json.loads(row[0]) for row in conn.execute("SELECT params FROM trials")]
    assert any(p.get("giris") == giris and p.get("cikis") == cikis for p in params_list)
