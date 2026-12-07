"""Çok stratejili portföy (aynı hesapta birden çok strateji) ve getiri korelasyonu: elle hesaplanabilen örnekler."""

import numpy as np
import pandas as pd
import pytest

from vela.engine.multi_strategy import (combine_weights, normalize_allocation, return_correlation, similar_pairs,
                                        sleeve_weights)
from vela.engine.portfolio import align_closes, run_portfolio

DAYS = pd.bdate_range("2024-01-01", periods=5)


def frame(values):
    return pd.DataFrame({"close": values}, index=DAYS[:len(values)])


def test_equal_allocation_when_no_weights_are_given():
    assert normalize_allocation({"a": None, "b": None}) == {"a": 0.5, "b": 0.5}


def test_given_weights_are_scaled_to_one():
    assert normalize_allocation({"a": 60, "b": 20}) == pytest.approx({"a": 0.75, "b": 0.25})


def test_mixed_weights_are_rejected():
    with pytest.raises(ValueError):
        normalize_allocation({"a": 60, "b": None})


def test_sleeve_weights_split_the_sleeve_among_its_own_symbols():
    """Kol (strateji) sadece kendi sembollerine yatırır; sermayesi kendi sembol sayısına bölünür."""
    closes = align_closes({"X": frame([10, 11, 12, 13, 14]), "Y": frame([5, 5, 5, 5, 5]), "Z": frame([1, 2, 3, 4, 5])})
    positions = {"X": pd.Series(1.0, index=DAYS), "Y": pd.Series([0, 1, 1, 0, 0], index=DAYS, dtype=float)}
    weights = sleeve_weights(closes, positions)
    assert list(weights.columns) == ["X", "Y", "Z"]
    assert weights["X"].tolist() == [0.5] * 5
    assert weights["Y"].tolist() == [0, 0.5, 0.5, 0, 0]
    assert weights["Z"].tolist() == [0] * 5  # başka kolun sembolü


def test_combined_weights_net_the_same_symbol_in_one_account():
    """İki kol aynı sembolde: hesapta tek pozisyon (biri alıyor, öteki nakitte → yarım pozisyon)."""
    a = pd.DataFrame({"X": [1.0, 1.0], "Y": [0.0, 0.0]}, index=DAYS[:2])
    b = pd.DataFrame({"X": [0.0, 1.0], "Y": [0.0, 0.0]}, index=DAYS[:2])
    combined = combine_weights({"a": a, "b": b}, {"a": 0.5, "b": 0.5})
    assert combined["X"].tolist() == [0.5, 1.0]
    assert combined["Y"].tolist() == [0.0, 0.0]
    assert (combined.abs().sum(axis=1) <= 1.0).all()


def test_combined_account_return_is_the_weighted_sum_of_sleeves_without_costs():
    """Maliyetsiz ve günlük yeniden dengelemeyle portföyün günlük getirisi = kolların ağırlıklı getirisi."""
    closes = align_closes({"X": frame([100, 110, 99, 99, 108.9]), "Y": frame([50, 50, 55, 55, 60.5])})
    a = sleeve_weights(closes, {"X": pd.Series(1.0, index=DAYS)})  # hep X'te
    b = sleeve_weights(closes, {"Y": pd.Series(1.0, index=DAYS)})  # hep Y'de
    combined = combine_weights({"a": a, "b": b}, {"a": 0.5, "b": 0.5})
    result = run_portfolio(closes, combined)
    ra = run_portfolio(closes, a)["returns"]
    rb = run_portfolio(closes, b)["returns"]
    # 2. gün: X +%10, Y 0 → +%5; 3. gün: X −%10, Y +%10 → 0
    assert result["returns"].iloc[1] == pytest.approx(0.05)
    assert result["returns"].iloc[2] == pytest.approx(0.0)
    assert result["returns"].tolist() == pytest.approx((0.5 * ra + 0.5 * rb).tolist())


def test_netting_in_one_account_saves_costs():
    """Aynı gün biri alıp öteki satarsa hesapta pozisyon değişmez, maliyet de olmaz."""
    closes = align_closes({"X": frame([100, 100, 100, 100, 100])})
    a = sleeve_weights(closes, {"X": pd.Series([1, 1, 0, 0, 0], index=DAYS, dtype=float)})
    b = sleeve_weights(closes, {"X": pd.Series([0, 0, 1, 1, 1], index=DAYS, dtype=float)})
    combined = combine_weights({"a": a, "b": b}, {"a": 0.5, "b": 0.5})
    equity = run_portfolio(closes, combined, cost_bps=100)["equity"]
    assert equity.iloc[-1] == pytest.approx(1 - 0.01 * 0.5)  # sadece ilk giriş (yarım pozisyon) maliyeti


def test_correlation_of_identical_and_opposite_returns():
    index = pd.bdate_range("2020-01-01", periods=100)
    rng = np.random.default_rng(1)
    base = pd.Series(rng.normal(0, 0.01, 100), index=index)
    other = pd.Series(rng.normal(0, 0.01, 100), index=index)
    returns = pd.DataFrame({"a": base, "b": base * 2, "c": -base, "d": other})
    corr = return_correlation(returns)
    assert corr.loc["a", "b"] == pytest.approx(1.0)
    assert corr.loc["a", "c"] == pytest.approx(-1.0)
    assert abs(corr.loc["a", "d"]) < 0.3
    assert corr.loc["a", "a"] == pytest.approx(1.0)


def test_correlation_is_missing_when_a_strategy_never_moves_or_too_few_days():
    index = pd.bdate_range("2020-01-01", periods=100)
    moving = pd.Series(np.random.default_rng(2).normal(0, 0.01, 100), index=index)
    returns = pd.DataFrame({"a": moving, "flat": 0.0, "short": moving.where(index >= index[90])})
    corr = return_correlation(returns, min_days=20)
    assert np.isnan(corr.loc["a", "flat"])  # hiç işlem yapmayan stratejinin korelasyonu tanımsız
    assert np.isnan(corr.loc["a", "short"])  # ortak gün sayısı az


def test_similar_pairs_are_flagged_and_sorted():
    corr = pd.DataFrame([[1.0, 0.9, 0.5, 0.1], [0.9, 1.0, 0.45, np.nan], [0.5, 0.45, 1.0, -0.8], [0.1, np.nan, -0.8, 1.0]],
                        index=list("abcd"), columns=list("abcd"))
    pairs = similar_pairs(corr)
    assert [(p["a"], p["b"], p["level"]) for p in pairs] == [("a", "b", "yuksek"), ("a", "c", "orta"), ("b", "c", "orta")]
    assert pairs[0]["correlation"] == pytest.approx(0.9)
