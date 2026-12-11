"""Strateji karmasında oynaklık hedefi (G-333): her kolun her sembolünde boyut oynaklığa göre küçülür."""

from test_portfolio_api import MA, MA_LONG, make, post  # noqa: F401  (fikstür)


def test_strategy_mix_applies_vol_target(make):
    client, _, _ = make()
    sleeves = [{"code": MA, "universe": "Bankalar"}, {"code": MA_LONG, "symbol": "GARAN.IS"}]
    plain = post(client, sleeves).json()
    body = post(client, sleeves, risk={"vol_target_pct": 5}).json()
    assert plain["risk"] is None
    assert body["risk"]["settings"]["vol_target_pct"] == 5
    assert body["portfolio"] != plain["portfolio"]
    # Sentetik veride yıllık oynaklık ~%19: %5 hedefle pozisyonlar küçülür, düşüş azalır.
    assert abs(body["portfolio"]["max_drawdown"]) < abs(plain["portfolio"]["max_drawdown"])
    assert any("Oynaklık hedefi %5" in note for note in body["notes"])
