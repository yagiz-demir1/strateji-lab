"""G-129: hazır stratejiler ve kural kurucu API'si."""

from fastapi.testclient import TestClient

from stratlab.strategies.python_strategy import compile_strategy
from stratlab.strategies.sandbox import check_code
from stratlab.web.app import create_app

BASE = "http://127.0.0.1:8000"


def client(tmp_path):
    return TestClient(create_app(source=lambda *a: None, store_root=tmp_path / "depo",
                                 results_db=tmp_path / "s.sqlite"), base_url=BASE)


def test_templates_list_five_compilable_strategies(tmp_path):
    items = client(tmp_path).get("/api/strategy/templates").json()
    assert [item["key"] for item in items] == ["ortalama-kesisimi", "rsi-donusu", "momentum-12-1",
                                               "bollinger-kirilimi", "macd"]
    for item in items:
        check_code(item["code"])
        assert compile_strategy(item["code"]).name


def test_rules_become_code(tmp_path):
    body = {
        "name": "Kesişim ve RSI",
        "entry": [{"left": {"name": "sma", "params": {"window": 20}}, "op": "crosses_above",
                   "right": {"name": "sma", "params": {"window": 50}}},
                  {"left": {"name": "rsi", "params": {"window": 14}}, "op": "<", "right": 70}],
        "exit": [{"left": {"name": "close"}, "op": "<", "right": {"name": "sma", "params": {"window": 50}}}],
        "entry_join": "ve", "exit_join": "veya", "direction": "uzun",
    }
    response = client(tmp_path).post("/api/strategy/rules-code", json=body)
    assert response.status_code == 200, response.text
    strategy = compile_strategy(response.json()["code"])
    assert strategy.name == "Kesişim ve RSI"
    assert strategy.params == {"sma_window": 20, "sma_window_2": 50, "rsi_window": 14, "esik_1": 70}


def test_bad_rules_are_400_or_422(tmp_path):
    c = client(tmp_path)
    rule = {"left": {"name": "yok"}, "op": ">", "right": 1}
    response = c.post("/api/strategy/rules-code", json={"name": "x", "entry": [rule], "exit": [rule]})
    assert response.status_code == 400 and "yok" in response.json()["detail"]
    ok = {"left": {"name": "close"}, "op": ">", "right": 1}
    assert c.post("/api/strategy/rules-code", json={"name": "x", "entry": [], "exit": [ok]}).status_code == 422
    assert c.post("/api/strategy/rules-code", json={"name": "x", "entry": [ok], "exit": [ok],
                                                    "direction": "yukari"}).status_code == 422
