"""Strateji kombinasyonları ve filtreleme testleri (G-048)."""

import pandas as pd
import pytest

import stratlab.strategies  # noqa: F401  (yerleşikler ve "kombinasyon" kayıt sistemine eklenir)
from stratlab.engine.backtest import run_backtest
from stratlab.strategies.combine import combine_positions, filter_positions
from stratlab.strategies.registry import get
from tests.helpers import load_fixture

P1 = pd.Series([1, 1, 0, 0])
P2 = pd.Series([1, 0, 1, 0])
P3 = pd.Series([1, 0, 0, 0])


def _values(series):
    """Karşılaştırma için değer listesi (tür farkı önemsiz)."""
    return [float(v) for v in series]


def test_combine_average():
    """Ortalama: [1, 1/3, 1/3, 0]."""
    assert _values(combine_positions([P1, P2, P3], "average")) == pytest.approx([1.0, 1 / 3, 1 / 3, 0.0])


def test_combine_weighted():
    """Ağırlıklar [2, 1, 1] toplamı 1'e ölçeklenir: [1, 0.5, 0.25, 0]."""
    assert _values(combine_positions([P1, P2, P3], "weighted", weights=[2.0, 1.0, 1.0])) == pytest.approx(
        [1.0, 0.5, 0.25, 0.0])


def test_combine_same_named_series():
    """Aynı adlı seriler (ör. hepsi "position") de doğru birleşir."""
    a, b = P1.rename("position"), P2.rename("position")
    assert _values(combine_positions([a, b], "weighted", weights=[3.0, 1.0])) == pytest.approx([1.0, 0.75, 0.25, 0.0])
    assert _values(combine_positions([a, b], "average")) == pytest.approx([1.0, 0.5, 0.5, 0.0])


def test_combine_weights_error():
    """Negatif ağırlık ya da yanlış sayıda ağırlık ValueError verir."""
    with pytest.raises(ValueError):
        combine_positions([P1], "weighted", weights=[-1.0])
    with pytest.raises(ValueError):
        combine_positions([P1, P2], "weighted", weights=[1.0])


def test_combine_vote_all_any():
    """Oylama [1, 0, 0, 0] (yarısından fazlası); hepsi [1, 0, 0, 0]; herhangi biri [1, 1, 1, 0]."""
    assert _values(combine_positions([P1, P2, P3], "vote")) == [1, 0, 0, 0]
    assert _values(combine_positions([P1, P2, P3], "all")) == [1, 0, 0, 0]
    assert _values(combine_positions([P1, P2, P3], "any")) == [1, 1, 1, 0]


def test_combine_vote_and_all_with_shorts():
    """Açığa satış oyları: çoğunluk −1 ise −1; hepsi −1 ise 'all' −1."""
    a, b, c = pd.Series([-1, -1, 1]), pd.Series([-1, 1, 1]), pd.Series([-1, -1, -1])
    assert _values(combine_positions([a, b, c], "vote")) == [-1, -1, 1]
    assert _values(combine_positions([a, b, c], "all")) == [-1, 0, 0]


def test_unknown_method_raises():
    """Bilinmeyen yöntem ValueError verir."""
    with pytest.raises(ValueError):
        combine_positions([P1], "median")


def test_filter_positions():
    """Filtre: kapı > 0 olan günlerde temel pozisyon, diğer günlerde 0."""
    assert _values(filter_positions(pd.Series([1, -1, 1, 1]), pd.Series([1, 1, 0, -1]))) == [1, -1, 0, 0]


def test_registered_combination_matches_manual_and_gate():
    """'kombinasyon' üyeleri kayıttan çalıştırır; filtre örneği: 'MACD al, ama sadece fiyat ortalamanın üstündeyken'.

    Test verisi kısa olduğu için 200 yerine 20 günlük ortalama kullanılır.
    """
    prices = load_fixture("dalgali")
    macd = get("macd").func(prices)
    trend = get("kural").func(prices, entry={"left": {"name": "close"}, "op": ">", "right": {"name": "sma", "params": {"window": 20}}},
                              exit={"left": {"name": "close"}, "op": "<", "right": {"name": "sma", "params": {"window": 20}}})
    combo = get("kombinasyon").func(prices, method="average", members=[{"name": "macd"}, {"name": "rsi_reversion"}],
                                    gate={"name": "kural", "params": {
                                        "entry": {"left": {"name": "close"}, "op": ">", "right": {"name": "sma", "params": {"window": 20}}},
                                        "exit": {"left": {"name": "close"}, "op": "<", "right": {"name": "sma", "params": {"window": 20}}}}})
    manual = filter_positions(combine_positions([macd, get("rsi_reversion").func(prices)], "average"), trend)
    assert _values(combo) == _values(manual)
    assert combo.between(-1, 1).all()


def test_nested_combination():
    """Kombinasyon üyesi başka bir kombinasyon olabilir."""
    prices = load_fixture("dalgali")
    inner = {"name": "kombinasyon", "params": {"method": "any", "members": [{"name": "macd"}, {"name": "rsi_reversion"}]}}
    outer = get("kombinasyon").func(prices, method="all", members=[inner, {"name": "bollinger_breakout"}])
    expected = combine_positions([combine_positions([get("macd").func(prices), get("rsi_reversion").func(prices)], "any"),
                                  get("bollinger_breakout").func(prices)], "all")
    assert _values(outer) == _values(expected)


def test_unknown_member_raises():
    """Kayıtlı olmayan üye ValueError verir."""
    with pytest.raises(ValueError):
        get("kombinasyon").func(load_fixture("dalgali"), members=[{"name": "yok"}])


def test_combination_backtest_cost_is_proportional():
    """Kombinasyonun kesirli pozisyonunda maliyet G-044 kuralına uyar: 0 → 0.5 geçişi 10 bps'in yarısı."""
    close = pd.Series([100.0, 100.0, 100.0], index=pd.date_range("2024-01-01", periods=3))
    positions = combine_positions([pd.Series([0, 1, 1], index=close.index), pd.Series([0, 0, 0], index=close.index)],
                                  "average")
    bt = run_backtest(close, positions, cost_bps=10.0)
    assert bt["equity"].iloc[-1] == pytest.approx(1 - 0.0005)
