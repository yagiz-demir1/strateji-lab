"""G-112: tarama yolunun hesap öncesi denetimleri (ızgara sınırları, güvenlik). Hesabın testleri kabul testinde."""

import pytest
from fastapi.testclient import TestClient

from stratlab.web.app import create_app
from stratlab.web.sweep_api import MAX_COMBOS, grid_combos

BASE = "http://127.0.0.1:8000"
CODE = '@strateji(ad="K", parametreler={"n": 20})\ndef k(f, g, p):\n    return f.close > g.sma(p.n), f.close < g.sma(p.n)\n'


def test_grid_combos_keeps_order_and_drops_repeats():
    assert grid_combos({"a": [1, 2], "b": [5.5]}) == [{"a": 1, "b": 5.5}, {"a": 2, "b": 5.5}]
    assert grid_combos({"a": [1, 1, 2]}) == [{"a": 1}, {"a": 2}]
    assert len(grid_combos({"a": list(range(20)), "b": list(range(10))})) == MAX_COMBOS


@pytest.mark.parametrize("grid, message", [
    ({}, "Izgara boş"),
    ({"a": []}, "en az bir değer"),
    ({"a": list(range(21))}, "en fazla 20 değer"),
    ({"a": [1], "b": [1], "c": [1], "d": [1], "e": [1]}, "en fazla 4 parametre"),
    ({"a": list(range(20)), "b": list(range(11))}, "en fazla 200 kombinasyon"),
])
def test_grid_limits(grid, message):
    with pytest.raises(ValueError, match=message):
        grid_combos(grid)


def test_route_rejects_before_running_anything(tmp_path):
    client = TestClient(create_app(store_root=tmp_path / "depo", results_db=tmp_path / "s.sqlite"), base_url=BASE)
    post = lambda body, origin=BASE: client.post("/api/strategy/sweep", json=body, headers={"Origin": origin})  # noqa: E731
    good = {"code": CODE, "symbol": "GARAN.IS", "grid": {"n": [10, 20]}}
    assert post(good, origin="http://kotu.example").status_code == 403
    assert post({**good, "symbol": "YOKBOYLE"}).status_code == 404
    assert post({**good, "grid": {}}).status_code == 400
    assert post({**good, "code": "import os\n" + CODE}).status_code == 400
    assert post({**good, "grid": {"n": ["on"]}}).status_code == 422
    assert post({**good, "assumptions": {"execution": "yarin"}}).status_code == 422
