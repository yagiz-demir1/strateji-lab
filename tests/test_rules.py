"""Kural kurucu (özel strateji) testleri (G-042)."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from stratlab.strategies.rsi_reversion import rsi_reversion_positions
from stratlab.strategies.rules import IndicatorSpec, Rule, rule_positions, rule_signal, spec_from_period
from tests.helpers import load_fixture


def _prices_from_close(close):
    """Sadece kapanıştan OHLCV verisi kurar (en yüksek = en düşük = kapanış)."""
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1000})


def test_cross_rules_hand_calculated_example():
    """close, sma(3)'ü yukarı keserse giriş, aşağı keserse çıkış: 10 günlük elle hesaplanan örnek.

    Kapanış [10, 9, 8, 9, 11, 12, 11, 9, 8, 10]; sma(3) 2. günden itibaren [9, 8.67, 9.33, 10.67, 11.33, 10.67, 9.33, 9].
    3. gün yukarı kesiş (8 ≤ 9, sonra 9 > 8.67) → al; 6. gün aşağı kesiş (11 < 11.33) → sat; 9. gün yukarı kesiş → al.
    """
    close = pd.Series([10, 9, 8, 9, 11, 12, 11, 9, 8, 10], dtype=float, index=pd.bdate_range("2024-01-01", periods=10))
    prices = _prices_from_close(close)
    entry = Rule(IndicatorSpec("close"), "crosses_above", IndicatorSpec("sma", {"window": 3}))
    exit_rule = Rule(IndicatorSpec("close"), "crosses_below", IndicatorSpec("sma", {"window": 3}))
    assert rule_positions(prices, entry, exit_rule).tolist() == [0, 0, 0, 1, 1, 1, 0, 0, 0, 1]


def test_rsi_rules_match_rsi_reversion_strategy():
    """rsi(14) < 30 giriş / rsi(14) > 70 çıkış, rsi_reversion_positions(close, 14, 30, 70) ile aynı sonucu verir."""
    for name in ["dalgali", "yukselen"]:
        close = load_fixture(name)["close"]
        prices = _prices_from_close(close)
        entry = Rule(IndicatorSpec("rsi", {"window": 14}), "<", 30)
        exit_rule = Rule(IndicatorSpec("rsi", {"window": 14}), ">", 70)
        expected = rsi_reversion_positions(close, 14, 30.0, 70.0)
        pd.testing.assert_series_equal(rule_positions(prices, entry, exit_rule), expected, check_names=False)


def test_rule_signal_example_from_task():
    """Görevdeki örnek: Rule(rsi(14), "<", 30), RSI'ın 30'un altında olduğu günlerde True; NaN günlerde False."""
    from stratlab.indicators.rsi import rsi

    close = load_fixture("dalgali")["close"]
    signal = rule_signal(_prices_from_close(close), Rule(IndicatorSpec("rsi", {"window": 14}), "<", 30))
    values = rsi(close, 14)
    assert signal.tolist() == (values < 30).fillna(False).tolist()
    assert not signal.iloc[:14].any()


def test_unknown_indicator_and_operator_raise():
    """Bilinmeyen gösterge ya da işlem ValueError verir."""
    prices = _prices_from_close(load_fixture("dalgali")["close"])
    with pytest.raises(ValueError):
        rule_signal(prices, Rule(IndicatorSpec("yok"), ">", 1))
    with pytest.raises(ValueError):
        rule_signal(prices, Rule(IndicatorSpec("close"), "==", 1))


def test_every_indicator_can_be_used_in_a_rule():
    """Listedeki her gösterge spec_from_period ile kurulup kuralda kullanılabilir (hata yok, uzunluk doğru)."""
    from stratlab.strategies.rules import INDICATOR_NAMES

    close = pd.Series(100 + 10 * np.sin(np.arange(120) / 6.0), index=pd.bdate_range("2024-01-01", periods=120))
    prices = pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000})
    for name in INDICATOR_NAMES:
        signal = rule_signal(prices, Rule(spec_from_period(name, 10), ">", 0))
        assert len(signal) == 120


def test_run_selected_with_rules_respects_period(tmp_path):
    """run_selected kurallarla da geliştirme dönemine keser (ayrılmış son 2 yıl kullanılmaz)."""
    from stratlab.ui.logic import run_selected
    from stratlab.validation.holdout import split_holdout

    dates = pd.bdate_range("2019-01-01", periods=900)
    close = pd.Series(100 + 10 * np.sin(np.arange(900) / 15.0), index=dates)
    data = pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000})
    rules = (Rule(IndicatorSpec("rsi", {"window": 14}), "<", 30), Rule(IndicatorSpec("rsi", {"window": 14}), ">", 70))
    res = run_selected("AAPL", "ozel", "2019-01-01", "2022-06-01", 10.0, source=lambda t, s, e: data,
                       cache_dir=str(tmp_path / "cache"), period="gelistirme", rules=rules)
    dev, _ = split_holdout(data, years=2)
    assert len(res["strat_equity"]) == len(dev)
    expected = rsi_reversion_positions(close, 14, 30.0, 70.0).loc[dev.index]
    assert res["positions"].tolist() == expected.tolist()


def test_ui_custom_strategy_runs_and_logs_rules(tmp_path, monkeypatch):
    """Arayüzde özel strateji kurulup çalıştırılınca hata yok, grafik var ve deneme kurallarıyla kaydedilir."""
    import json
    import sqlite3
    from streamlit.testing.v1 import AppTest
    import stratlab.ui.logic as logic

    def wave_source(ticker, start, end):
        dates = pd.bdate_range(start, periods=900)
        close = 100 + 10 * np.sin(np.arange(900) / 15.0)
        return pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000},
                            index=dates)

    real_run_selected = logic.run_selected
    monkeypatch.setattr(logic, "run_selected", lambda **kw: real_run_selected(
        **kw, source=wave_source, cache_dir=str(tmp_path / "cache")))
    db_path = str(tmp_path / "sonuclar.sqlite")
    app_path = Path(__file__).parent.parent / "src" / "stratlab" / "ui" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    at.sidebar.text_input(key="db_path_input").set_value(db_path).run()
    at.sidebar.selectbox(key="strategy_select").set_value("ozel").run()
    at.sidebar.selectbox(key="exit_side").set_value("Gösterge").run()
    at.sidebar.selectbox(key="exit_op").set_value("crosses_below").run()
    at.sidebar.button[0].click().run()

    assert not at.exception
    assert len(at.error) == 0
    assert len(at.get("plotly_chart")) == 1
    with sqlite3.connect(db_path) as conn:
        strategy, params = conn.execute("SELECT strategy, params FROM trials").fetchone()
    assert strategy == "ozel"
    logged = json.loads(params)
    assert logged["giris"]["op"] == "<" and logged["giris"]["right"] == 30.0
    assert logged["cikis"]["op"] == "crosses_below" and logged["cikis"]["right"]["name"] == "sma"
