"""Monte Carlo testi (G-137): işlemlerin sırası karıştırılır ve işlemler yeniden örneklenir. Ağa çıkılmaz.

Sermaye eğrisi işlem bloklarına bölünür (bir işlemin başladığı günden sonrakinin başladığı güne kadar, aradaki nakit
günleri dahil); bloklar gün gün yolu korunarak yeniden dizilir. Sonuçlar sabit tohumla her çalıştırmada aynıdır.
"""

import numpy as np
import pandas as pd
import pytest

from vela.metrics.basic import max_drawdown
from vela.validation.monte_carlo import monte_carlo


def build(trade_returns, hold=3, gap=2):
    """Her işlem `hold` gün pozisyonda, sonra `gap` gün nakitte; işlemin getirisi son pozisyon gününde gelir."""
    positions, factors = [0.0], []
    for value in trade_returns:
        positions += [1.0] * hold + [0.0] * gap
        factors += [1.0] * (hold - 1) + [1.0 + value] + [1.0] * gap
    # i. gündeki pozisyon i+1. günün hareketini kazanır: ilk faktör 1. güne yazılır.
    equity = np.concatenate(([1.0], np.cumprod(factors)))[: len(positions)]
    index = pd.bdate_range("2020-01-01", periods=len(positions))
    return pd.Series(equity, index=index), pd.Series(positions, index=index)


def test_shuffle_keeps_total_return_and_reports_the_real_drawdown():
    rng = np.random.default_rng(3)
    equity, positions = build(rng.normal(0.01, 0.05, 40))
    result = monte_carlo(equity, positions, n_sims=500)
    assert result["trades"] == 40 and result["simulations"] == 500
    assert result["actual"]["total_return"] == pytest.approx(equity.iloc[-1] / equity.iloc[0] - 1)
    assert result["actual"]["max_drawdown"] == pytest.approx(max_drawdown(equity))
    # Sıra değişince bileşik toplam getiri değişmez; düşüş değişir.
    assert result["shuffle"]["total_return"] == pytest.approx(result["actual"]["total_return"])
    dd = result["shuffle"]["drawdown"]
    assert dd["p5"] <= dd["p50"] <= dd["p95"] <= 0


def test_same_input_gives_the_same_result():
    equity, positions = build(np.random.default_rng(1).normal(0.0, 0.04, 25))
    assert monte_carlo(equity, positions) == monte_carlo(equity, positions)


def test_alternating_winners_and_losers_is_a_lucky_order():
    equity, positions = build([0.05, -0.04] * 15)  # gerçek sırada kayıplar hiç art arda gelmiyor
    result = monte_carlo(equity, positions)
    assert result["shuffle"]["worse_share"] >= 0.9
    assert result["lucky"] is True


def test_losers_first_is_not_a_lucky_order():
    equity, positions = build([-0.04] * 15 + [0.05] * 15)  # en kötü sıra: bütün kayıplar başta
    result = monte_carlo(equity, positions)
    assert result["shuffle"]["worse_share"] == pytest.approx(0.0)
    assert result["lucky"] is False


def test_bootstrap_loss_probability_follows_the_trades():
    winners = monte_carlo(*build([0.02] * 12 + [0.01] * 12))
    assert winners["bootstrap"]["loss_probability"] == 0.0
    losers = monte_carlo(*build([-0.02] * 12 + [-0.01] * 12))
    assert losers["bootstrap"]["loss_probability"] == 1.0
    mixed = monte_carlo(*build(np.random.default_rng(5).normal(0.0, 0.05, 30)))
    total = mixed["bootstrap"]["total_return"]
    assert total["p5"] < total["p50"] < total["p95"]
    assert 0.0 < mixed["bootstrap"]["loss_probability"] < 1.0


def test_cash_interest_between_trades_stays_in_the_total():
    equity, positions = build([0.03, -0.02] * 6)
    equity = equity * np.cumprod(np.full(len(equity), 1.0001))  # nakit ve pozisyon günleri küçük faiz kazanır
    result = monte_carlo(equity, positions)
    assert result["shuffle"]["total_return"] == pytest.approx(equity.iloc[-1] / equity.iloc[0] - 1)


def test_too_few_trades_is_not_simulated():
    result = monte_carlo(*build([0.02, -0.01, 0.03]))
    assert result["trades"] == 3
    assert result["shuffle"] is None and result["bootstrap"] is None
    assert "10" in result["reason"]


def test_single_strategy_test_reports_monte_carlo(tmp_path, monkeypatch):
    """Tek testin yanıtında `monte_carlo`: gerçek değerler yanıttaki metriklerle aynı."""
    from fastapi.testclient import TestClient

    from vela.web.app import create_app

    monkeypatch.setenv("VELA_HOLDOUT_START", "2030-01-01")
    index = pd.bdate_range("2016-01-01", "2023-12-29", name="date")
    close = 100 * np.exp(np.cumsum(np.random.default_rng(11).normal(0.0003, 0.012, len(index))))
    frame = pd.DataFrame({"open": close, "high": close * 1.004, "low": close * 0.996, "close": close,
                          "volume": 1000.0}, index=index)
    app = create_app(source=lambda t, s, e: frame, store_root=tmp_path / "depo", results_db=tmp_path / "s.sqlite")
    client = TestClient(app, base_url="http://127.0.0.1:8000")
    code = ('@strateji(ad="Ortalama", parametreler={"n": 20})\ndef o(f, g, p):\n'
            '    return f.close > g.sma(p.n), f.close < g.sma(p.n)\n')
    body = {"symbol": "GARAN.IS", "timeframe": "1d", "code": code, "cost_bps": 10, "period": "gelistirme"}
    response = client.post("/api/strategy/test", json=body, headers={"Origin": "http://127.0.0.1:8000"})
    assert response.status_code == 200, response.text
    result = response.json()
    mc = result["monte_carlo"]
    assert mc["trades"] == result["metrics"]["trades"] >= 10
    assert mc["actual"]["total_return"] == pytest.approx(result["metrics"]["total_return"])
    assert mc["actual"]["max_drawdown"] == pytest.approx(result["metrics"]["max_drawdown"])
    assert 0.0 <= mc["shuffle"]["worse_share"] <= 1.0
    assert 0.0 <= mc["bootstrap"]["loss_probability"] <= 1.0


def test_equity_at_or_below_zero_is_not_simulated():
    """Sermaye sıfıra inerse (ör. açığa satışta fiyat ikiye katlanır) bölme bozulur: hesaplanmaz, yanıt JSON kalır."""
    equity, positions = build([0.02, -0.01] * 8)
    equity.iloc[20:] = 0.0
    result = monte_carlo(equity, positions)
    assert result["shuffle"] is None and result["actual"] is None
    assert "sıfır" in result["reason"]


def test_misaligned_dates_are_rejected():
    equity, positions = build([0.02, -0.01] * 8)
    with pytest.raises(ValueError):
        monte_carlo(equity, positions.shift(1, freq="B"))
