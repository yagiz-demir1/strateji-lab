"""Tek testin üç yan hesabı hızlı ve az bellekli, sonuçları eskisiyle aynı (G-230, Yağız 11.12).

"Test et" 20 yıllık günlük veride ~600 ms sürüyordu; 450 ms'si strateji değil şu üç hesaptı:
- Sharpe farkı testi (258 ms, geçici ~260 MB bellek): 2000 örneklemin her günü tek tek kopyalanıyordu.
- Monte Carlo (167 ms): 2000 yolun her günü tek tek çarpılıyordu.
- İşlem listesi (25 ms): her gün için Python döngüsü.
Yeni hesaplar blok toplamları/özetleriyle çalışır. Bu dosya sonuçların eski hesapla aynı kaldığını (aşağıdaki
`eski_*` fonksiyonları eski kodun kopyasıdır) ve iş miktarının gün sayısıyla değil blok sayısıyla büyüdüğünü denetler.
"""

import math
import time
import tracemalloc

import numpy as np
import pandas as pd
import pytest

from vela.metrics.trades import trade_start_indices
from vela.ui.workshop import trade_list
from vela.validation import monte_carlo as mc
from vela.validation.monte_carlo import monte_carlo
from vela.validation.sharpe_test import sharpe_diff_test

MB = 1024 * 1024


def returns(n, seed, scale=0.015):
    index = pd.bdate_range("2006-01-02", periods=n)
    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(0.0003, scale, n), index=index), pd.Series(rng.normal(0.0002, scale, n), index=index)


def market(n, seed):
    """(fiyat tablosu, pozisyon, sermaye eğrisi): pozisyon rastgele uzun/kısa/nakit bloklarından oluşur."""
    index = pd.bdate_range("2006-01-02", periods=n)
    rng = np.random.default_rng(seed)
    close = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0002, 0.015, n))), index=index)
    state = rng.choice([0.0, 1.0, -1.0, 0.5], size=n // 7 + 1, p=[0.4, 0.35, 0.15, 0.1])
    positions = pd.Series(np.repeat(state, 7)[:n], index=index)
    daily = close.pct_change().fillna(0.0) * positions.shift(1).fillna(0.0)
    equity = (1.0 + daily).cumprod()
    return pd.DataFrame({"close": close}), positions, equity


# --- Eski hesapların kopyası (11.12 ana dal) -----------------------------------------------------------------

def eski_sharpe_diff(ret_a, ret_b, n_boot=2000, block=None, seed=0, skip_flat=False):
    n = len(ret_a)
    used_block = block if block is not None else max(1, round(n ** (1 / 3)))
    std_a, std_b = float(ret_a.std(ddof=1)), float(ret_b.std(ddof=1))
    root = math.sqrt(252)
    diff = float(root * float(ret_a.mean()) / std_a - root * float(ret_b.mean()) / std_b)
    rng = np.random.default_rng(seed)
    k_blocks = math.ceil(n / used_block)
    starts = rng.integers(0, n, size=(n_boot, k_blocks))
    offsets = np.arange(used_block)
    picks = (starts[:, :, None] + offsets[None, None, :]).reshape(n_boot, k_blocks * used_block)[:, :n] % n
    vals_a, vals_b = ret_a.values[picks], ret_b.values[picks]
    with np.errstate(divide="ignore", invalid="ignore"):
        sharpes_a = root * vals_a.mean(axis=1) / vals_a.std(axis=1, ddof=1)
        sharpes_b = root * vals_b.mean(axis=1) / vals_b.std(axis=1, ddof=1)
    if skip_flat:  # tamamen düz örneklem sayılmaz (eski kodun `std > 0` ile amaçladığı)
        sharpes_a[(vals_a == vals_a[:, :1]).all(axis=1)] = np.nan
        sharpes_b[(vals_b == vals_b[:, :1]).all(axis=1)] = np.nan
    diffs = sharpes_a - sharpes_b
    diffs = diffs[~np.isnan(diffs)]
    return {"diff": diff, "p_value": float(np.mean(np.abs(diffs - diff) >= np.abs(diff))),
            "ci_low": float(np.percentile(diffs, 2.5)), "ci_high": float(np.percentile(diffs, 97.5)),
            "block": used_block}


def eski_simulate(start, blocks, orders):
    drawdowns, finals = [], []
    for first in range(0, len(orders), 100):
        rows = [np.concatenate([start, *(blocks[i] for i in order)]) for order in orders[first:first + 100]]
        width = max(len(row) for row in rows)
        factors = np.ones((len(rows), width + 1))
        for number, row in enumerate(rows):
            factors[number, 1:len(row) + 1] = row
        paths = np.cumprod(factors, axis=1)
        peaks = np.maximum.accumulate(paths, axis=1)
        drawdowns.append((paths / peaks - 1.0).min(axis=1))
        finals.append(paths[:, -1])
    return np.concatenate(drawdowns), np.concatenate(finals)


def eski_trade_list(prices, positions):
    close = prices["close"]
    trades, active = [], None
    pos = positions.fillna(0.0).astype(float)
    for i in range(len(pos)):
        current = pos.iloc[i]
        previous = pos.iloc[i - 1] if i > 0 else 0.0
        if active is not None and (current == 0 or np.sign(current) != np.sign(previous)):
            active["cikis_tarihi"] = pos.index[i]
            active["cikis_fiyati"] = float(close.iloc[i])
            ratio = active["cikis_fiyati"] / active["giris_fiyati"]
            active["getiri"] = ratio - 1.0 if active["yon"] == "uzun" else 1.0 - ratio
            active["gun"] = i - pos.index.get_loc(active["giris_tarihi"])
            trades.append(active)
            active = None
        if current != 0 and active is None:
            active = {"giris_tarihi": pos.index[i], "giris_fiyati": float(close.iloc[i]), "cikis_tarihi": pd.NaT,
                      "cikis_fiyati": np.nan, "yon": "uzun" if current > 0 else "kisa", "getiri": 0.0, "gun": 0}
    if active is not None:
        last = len(pos) - 1
        active["gun"] = last - pos.index.get_loc(active["giris_tarihi"])
        ratio = float(close.iloc[last]) / active["giris_fiyati"]
        active["getiri"] = ratio - 1.0 if active["yon"] == "uzun" else 1.0 - ratio
        trades.append(active)
    return pd.DataFrame(trades)


# --- Sharpe farkı testi --------------------------------------------------------------------------------------

@pytest.mark.parametrize("n, block, seed", [(30, None, 0), (257, None, 1), (1000, 7, 2), (5457, None, 3), (64, 64, 4),
                                            (100, 1, 5), (333, 200, 6)])
def test_sharpe_diff_matches_the_old_calculation(n, block, seed):
    a, b = returns(n, seed)
    new = sharpe_diff_test(a, b, n_boot=500, block=block, seed=seed)
    old = eski_sharpe_diff(a, b, n_boot=500, block=block, seed=seed)
    assert new["block"] == old["block"]
    assert new["diff"] == pytest.approx(old["diff"], rel=1e-12)
    assert new["p_value"] == pytest.approx(old["p_value"], abs=1e-12)
    assert new["ci_low"] == pytest.approx(old["ci_low"], rel=1e-8, abs=1e-10)
    assert new["ci_high"] == pytest.approx(old["ci_high"], rel=1e-8, abs=1e-10)


@pytest.mark.parametrize("seed", range(6))
def test_sharpe_diff_skips_flat_samples(seed):
    """Az işlem yapan stratejide örneklem tamamen düz (hep nakit, her gün aynı faiz) çıkabilir: Sharpe'ı tanımsızdır
    ve sayılmaz. Eski kod bunu `std > 0` ile amaçlıyordu ama düz örneklemin oynaklığı yuvarlama gürültüsüyle
    1e-19 çıkıyor, Sharpe'ı 4e16 sayılıyor ve güven aralığının üst ucu bozuluyordu. Yeni hesap düzlüğü tam denetler."""
    index = pd.bdate_range("2020-01-01", periods=60)
    rng = np.random.default_rng(seed)
    a = pd.Series(0.0003, index=index)  # nakit faizi: her gün aynı
    a.iloc[rng.integers(0, 60, size=2)] = [0.031, -0.017]
    b = pd.Series(rng.normal(0.0005, 0.02, 60), index=index)
    new = sharpe_diff_test(a, b, n_boot=400, block=20, seed=seed)
    expected = eski_sharpe_diff(a, b, n_boot=400, block=20, seed=seed, skip_flat=True)
    assert eski_sharpe_diff(a, b, n_boot=400, block=20, seed=seed)["ci_high"] > 1e12  # eski hata
    assert abs(new["ci_high"]) < 100
    assert new["p_value"] == pytest.approx(expected["p_value"], abs=1e-12)
    assert new["ci_low"] == pytest.approx(expected["ci_low"], rel=1e-8, abs=1e-10)
    assert new["ci_high"] == pytest.approx(expected["ci_high"], rel=1e-8, abs=1e-10)


def test_sharpe_diff_memory_does_not_grow_with_days():
    """Eski hesap 20 yılda ~260 MB ayırıyordu (2000 örneklem × 5457 gün × 3 dizi); yenisi 40 MB'ın altında kalır."""
    a, b = returns(5457, 0)
    tracemalloc.start()
    try:
        sharpe_diff_test(a, b)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 40 * MB, f"{peak / MB:.0f} MB"


# --- Monte Carlo ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("n, seed", [(400, 0), (1500, 1), (5457, 2)])
def test_monte_carlo_matches_the_old_calculation(n, seed):
    _, positions, equity = market(n, seed)
    values = equity.to_numpy()
    factors = values[1:] / values[:-1]
    starts = trade_start_indices(positions)
    edges = list(starts) + [len(factors)]
    start, blocks = factors[: starts[0]], [factors[a:b] for a, b in zip(edges, edges[1:])]
    rng = np.random.default_rng(seed)
    shuffles = np.array([rng.permutation(len(blocks)) for _ in range(300)])
    samples = rng.integers(0, len(blocks), size=(300, len(blocks)))
    for orders in (shuffles, samples):
        new_dd, new_final = mc._simulate(start, blocks, orders)
        old_dd, old_final = eski_simulate(start, blocks, orders)
        np.testing.assert_allclose(new_dd, old_dd, rtol=1e-9, atol=1e-12)
        np.testing.assert_allclose(new_final, old_final, rtol=1e-9)


def test_monte_carlo_handles_an_empty_last_block_and_no_start():
    """İlk gün başlayan (sabit başlangıç yok) ve son gün başlayan (boş blok) işlemler."""
    start = np.array([])
    blocks = [np.array([1.1, 0.8, 1.05]), np.array([0.9, 0.95]), np.array([])]
    orders = np.array([[0, 1, 2], [2, 1, 0], [1, 1, 2], [2, 2, 2]])
    new_dd, new_final = mc._simulate(start, blocks, orders)
    old_dd, old_final = eski_simulate(start, blocks, orders)
    np.testing.assert_allclose(new_dd, old_dd, rtol=1e-12, atol=1e-15)
    np.testing.assert_allclose(new_final, old_final, rtol=1e-12)


def test_monte_carlo_work_does_not_grow_with_days():
    """Yollar gün gün kurulmaz: aynı girdide eski hesaptan en az 5 kat hızlıdır (ölçülen: ~30 kat)."""
    _, positions, equity = market(5457, 0)
    values = equity.to_numpy()
    factors = values[1:] / values[:-1]
    starts = trade_start_indices(positions)
    edges = list(starts) + [len(factors)]
    start, blocks = factors[: starts[0]], [factors[a:b] for a, b in zip(edges, edges[1:])]
    orders = np.random.default_rng(0).integers(0, len(blocks), size=(1000, len(blocks)))

    def best(function):
        times = []
        for _ in range(3):
            began = time.perf_counter()
            function(start, blocks, orders)
            times.append(time.perf_counter() - began)
        return min(times)

    assert best(mc._simulate) * 5 < best(eski_simulate)
    assert monte_carlo(equity, positions)["bootstrap"] is not None


# --- İşlem listesi -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("n, seed", [(1, 0), (2, 1), (50, 2), (400, 3), (5457, 4)])
def test_trade_list_matches_the_old_calculation(n, seed):
    prices, positions, _ = market(n, seed)
    positions.iloc[::11] = np.nan  # boş gün nakit sayılır
    new, old = trade_list(prices, positions), eski_trade_list(prices, positions)
    if old.empty:
        assert new.empty and list(new.columns) == ["giris_tarihi", "giris_fiyati", "cikis_tarihi", "cikis_fiyati",
                                                   "yon", "getiri", "gun"]
        return
    pd.testing.assert_frame_equal(new.reset_index(drop=True), old[list(new.columns)], check_dtype=False,
                                  check_exact=False, rtol=1e-12)
    assert new.to_dict("records")[-1]["gun"] == old.to_dict("records")[-1]["gun"]


def test_trade_list_open_trade_at_the_end_and_direction_flip():
    index = pd.bdate_range("2024-01-01", periods=6)
    prices = pd.DataFrame({"close": [10.0, 11.0, 12.0, 9.0, 9.9, 11.0]}, index=index)
    trades = trade_list(prices, pd.Series([0, 1, 1, -1, -1, -1], index=index))
    assert trades["yon"].tolist() == ["uzun", "kisa"]
    assert trades["gun"].tolist() == [2, 2]
    assert trades["getiri"].tolist() == pytest.approx([9 / 11 - 1, 1 - 11 / 9])
    assert trades["cikis_tarihi"].iloc[0] == index[3] and pd.isna(trades["cikis_tarihi"].iloc[1])
    assert pd.isna(trades["cikis_fiyati"].iloc[1])


def test_trade_list_does_not_loop_over_days(monkeypatch):
    """Gün başına Python döngüsü yok: 20 yıllık seride `.iloc` ile tek tek okuma yapılmaz."""
    prices, positions, _ = market(5457, 0)
    calls = {"n": 0}
    original = pd.Series.__getitem__

    def counting(self, key):
        calls["n"] += 1
        return original(self, key)

    from pandas.core.indexing import _iLocIndexer
    original_iloc = _iLocIndexer.__getitem__

    def counting_iloc(self, key):
        calls["n"] += 1
        return original_iloc(self, key)

    monkeypatch.setattr(pd.Series, "__getitem__", counting)
    monkeypatch.setattr(_iLocIndexer, "__getitem__", counting_iloc)
    trade_list(prices, positions)
    assert calls["n"] < 100, calls["n"]
