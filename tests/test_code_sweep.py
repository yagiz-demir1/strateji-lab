"""Parametre taraması hesabı (sweep_report) testleri (G-112)."""

import json
import numpy as np
import pandas as pd
import pytest

from stratlab.validation.code_sweep import sweep_report


def generate_series(years: int = 6) -> pd.Series:
    """Testler için sentetik dalgalı yükselen kapanış serisi üretir."""
    index = pd.bdate_range("2015-01-01", f"{2015 + years - 1}-12-31", name="date")
    wave = 1 + 0.003 * np.sin(np.arange(len(index)) / 4.0)
    return pd.Series(100.0 * (1.0008 ** np.arange(len(index))) * wave, index=index)


def test_sweep_report_ranking_and_errors_at_end():
    close = generate_series(5)
    results = [
        {"params": {"p": 2}, "positions": pd.Series(0, index=close.index), "error": None},
        {"params": {"p": 1}, "positions": pd.Series(1, index=close.index), "error": None},
        {"params": {"p": 0}, "positions": None, "error": "Geçersiz parametre"},
    ]
    report = sweep_report(results, close, cost_bps=5.0)

    assert set(report.keys()) == {"combos", "best", "benchmark", "deflated_sharpe", "walk_forward"}
    combos = report["combos"]
    assert len(combos) == 3
    # p=1 pozitif getiri/Sharpe ile birinci, p=2 sıfır Sharpe ile ikinci, p=0 hatalı olarak sonuncu
    assert [c["params"] for c in combos] == [{"p": 1}, {"p": 2}, {"p": 0}]
    assert report["best"] == combos[0]
    assert "error" in combos[2]
    assert combos[2]["error"] == "Geçersiz parametre"


def test_undefined_sharpe_is_zero():
    close = generate_series(4)
    # Hep 0 pozisyon olan kombinasyon
    results = [
        {"params": {"p": 10}, "positions": pd.Series(0, index=close.index), "error": None},
    ]
    report = sweep_report(results, close)
    combo = report["combos"][0]
    assert combo["sharpe"] == 0.0
    assert combo["total_return"] == 0.0
    assert combo["trades"] == 0


def test_options_passed_to_strategy_and_benchmark():
    close = generate_series(5)
    results = [
        {"params": {"p": 1}, "positions": pd.Series(1, index=close.index), "error": None},
    ]
    open_prices = close * 0.995
    options = {"execution": "next_open", "open_prices": open_prices, "borrow_bps": 0.0}

    report_with_opts = sweep_report(results, close, cost_bps=10.0, options=options)
    report_plain = sweep_report(results, close, cost_bps=10.0)

    assert report_with_opts["combos"][0]["total_return"] != report_plain["combos"][0]["total_return"]
    assert report_with_opts["benchmark"]["total_return"] != report_plain["benchmark"]["total_return"]


def test_deflated_sharpe_none_for_single_working_combination():
    close = generate_series(4)
    results = [
        {"params": {"p": 1}, "positions": pd.Series(1, index=close.index), "error": None},
        {"params": {"p": 0}, "positions": None, "error": "Hata"},
    ]
    report = sweep_report(results, close)
    assert report["deflated_sharpe"] is None


def test_walk_forward_selection_uses_only_training_period():
    """Eğitim dönemindeki seçim, test dönemindeki fiyatlar değişse bile aynı kalmalıdır."""
    close = generate_series(6)
    results = [
        {"params": {"p": "long"}, "positions": pd.Series(1, index=close.index), "error": None},
        {"params": {"p": "flat"}, "positions": pd.Series(0, index=close.index), "error": None},
    ]
    report1 = sweep_report(results, close, cost_bps=0.0)
    walk1 = report1["walk_forward"]
    chosen1 = [w["params"] for w in walk1["windows"]]

    # Test dönemi (son 1 yıl) kapanışlarını bozup sert düşürsek bile eğitim aynı kaldığından seçim değişmemeli
    modified_close = close.copy()
    modified_close.iloc[-250:] = modified_close.iloc[-250:] * 0.5
    report2 = sweep_report(results, modified_close, cost_bps=0.0)
    walk2 = report2["walk_forward"]
    chosen2 = [w["params"] for w in walk2["windows"]]

    assert chosen1 == chosen2


def test_short_history_walk_forward_is_none():
    close = generate_series(2)
    results = [
        {"params": {"p": 1}, "positions": pd.Series(1, index=close.index), "error": None},
    ]
    report = sweep_report(results, close)
    assert report["walk_forward"] is None


def test_no_working_combinations_raises_value_error():
    close = generate_series(3)
    results = [
        {"params": {"p": 0}, "positions": None, "error": "hata 1"},
        {"params": {"p": -1}, "positions": None, "error": "hata 2"},
    ]
    with pytest.raises(ValueError, match="çalışan kombinasyon yok"):
        sweep_report(results, close)


def test_report_is_json_serializable():
    close = generate_series(5)
    results = [
        {"params": {"p": 1}, "positions": pd.Series(1, index=close.index), "error": None},
        {"params": {"p": 2}, "positions": pd.Series(0, index=close.index), "error": None},
        {"params": {"p": 3}, "positions": None, "error": "hata"},
    ]
    report = sweep_report(results, close, cost_bps=5.0)
    # JSON serialization hata vermemeli (numpy türleri olmamalı)
    dumped = json.dumps(report)
    assert isinstance(dumped, str)
