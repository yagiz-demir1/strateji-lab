"""Oynaklık hedefi strateji testinde, toplu testte ve strateji karmasında (G-333). Ağa çıkılmaz."""

import pytest

from vela.engine.backtest import run_backtest
from vela.metrics import equity_metrics
from vela.strategies.python_strategy import compile_strategy
from vela.ui import watchlists
from vela.web.risk_settings import RiskSettings, sized_positions
from test_assumptions_api import MA, OWN, frame, make  # noqa: F401  (fikstür)
from test_risk_api import BANKS, batch, run


def test_single_test_uses_vol_target_like_the_engine(make):
    client = make()
    plain = run(client).json()
    body = run(client, {"vol_target_pct": 10}).json()
    prices = frame("GARAN.IS")
    raw = compile_strategy(MA).positions(prices)
    sized, info = sized_positions(prices, raw, RiskSettings(vol_target_pct=10))
    expected = equity_metrics(run_backtest(prices["close"], sized, cost_bps=10)["equity"])
    assert body["metrics"]["total_return"] == pytest.approx(expected["total_return"])
    risk = body["risk"]
    assert risk["settings"]["vol_target_pct"] == 10
    assert risk["avg_size"] == pytest.approx(info["avg_size"]) and 0 < risk["avg_size"] <= 1
    assert risk["rebalances"] == info["rebalances"]
    assert risk["without"]["total_return"] == pytest.approx(plain["metrics"]["total_return"])
    assert any("Oynaklık hedefi %10" in note for note in body["notes"])
    assert not any("kapanışla kontrol" in note for note in body["notes"])  # zarar kes seçilmedi


def test_vol_target_needs_no_stop_and_bad_values_are_refused(make):
    client = make()
    assert run(client, {"vol_target_pct": 15}).status_code == 200
    assert run(client, {"vol_target_pct": 0}).status_code == 422
    assert run(client, {"vol_target_pct": 250}).status_code == 422
    assert run(client, {"vol_target_pct": 15, "vol_window": 1}).status_code == 422


def test_batch_applies_vol_target_per_symbol(make):
    watchlists.save_watchlist("Bankalar", BANKS)
    client = make()
    plain = batch(client).json()
    body = batch(client, {"vol_target_pct": 5}).json()
    assert body["risk"] is not None
    assert body["summary"]["portfolio"] != plain["summary"]["portfolio"]

