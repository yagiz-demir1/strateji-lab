"""Strateji kayıt sistemi ve eklenti testleri (G-047)."""


import pandas as pd
import pytest

from vela.strategies import STRATEGIES, STRATEGY_PARAMS
from vela.strategies.registry import StrategyDef, get, load_plugins, names, register
from vela.strategies.rsi_reversion import rsi_reversion_positions
from vela.ui.params import PARAM_SPECS, build_strategy
from tests.helpers import load_fixture


def _prices():
    """Dalgalı fikstürden OHLCV tablosu."""
    return load_fixture("dalgali")


def test_builtin_strategies_are_registered():
    """5 klasik strateji ve kural kurucu kayıtlı; kartlar bağlı."""
    for name in list(STRATEGIES) + ["kural"]:
        assert name in names()
    assert get("macd").card is not None and get("macd").card.name == "macd"
    assert get("kural").card is None


def test_duplicate_name_raises():
    """Aynı ad iki kez kaydedilirse ValueError."""
    with pytest.raises(ValueError):
        register(StrategyDef("macd", lambda prices: prices["close"] * 0))


def test_unknown_strategy_raises():
    """Kayıtlı olmayan ad ValueError verir."""
    with pytest.raises(ValueError):
        get("yok_boyle_strateji")


def test_every_strategy_returns_bounded_positions_and_matches_defaults():
    """Her kayıtlı klasik strateji len(prices) uzunlukta, −1..1 pozisyon verir; parametresiz çağrı STRATEGIES ile aynı."""
    prices = _prices()
    for name in STRATEGIES:
        positions = get(name).func(prices)
        assert len(positions) == len(prices)
        assert positions.between(-1, 1).all()
        pd.testing.assert_series_equal(positions, STRATEGIES[name](prices["close"]), check_names=False)


def test_params_are_passed_through():
    """Parametre verilince alttaki fonksiyona gider ve build_strategy ile aynı sonucu verir."""
    prices = _prices()
    via_registry = get("ma_crossover").func(prices, fast=5, slow=20, ma_type="ema")
    via_build = build_strategy("ma_crossover", {"fast": 5, "slow": 20, "ma_type": "ema"})(prices["close"])
    pd.testing.assert_series_equal(via_registry, via_build, check_names=False)


def test_rule_strategy_accepts_json_like_dicts():
    """'kural' stratejisi sözlük biçimindeki kurallarla rsi_reversion ile aynı sonucu verir (JSON deney tanımları için)."""
    prices = _prices()
    entry = {"left": {"name": "rsi", "params": {"window": 14}}, "op": "<", "right": 30}
    exit_rule = {"left": {"name": "rsi", "params": {"window": 14}}, "op": ">", "right": 70}
    result = get("kural").func(prices, entry=entry, exit=exit_rule)
    expected = rsi_reversion_positions(prices["close"], 14, 30.0, 70.0)
    pd.testing.assert_series_equal(result, expected, check_names=False)


def test_param_specs_come_from_registry_and_defaults_unchanged():
    """Arayüzdeki PARAM_SPECS kayıttaki tanımlarla aynı; STRATEGY_PARAMS değişmedi."""
    for name in STRATEGIES:
        assert PARAM_SPECS[name] == get(name).param_specs
        for key, value in STRATEGY_PARAMS[name].items():
            assert get(name).param_specs[key]["default"] == value


def test_plugin_module_registers_itself(tmp_path, monkeypatch):
    """Geçici bir eklenti paketi yüklenince stratejisi names() içinde görünür ve çalışır; tekrar yükleme hata vermez."""
    package = tmp_path / "ornek_eklentiler"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "ortalama_ustu.py").write_text(
        "from vela.strategies.registry import StrategyDef, register\n"
        "def positions(prices, window=5):\n"
        "    return (prices['close'] > prices['close'].rolling(window).mean()).astype(int)\n"
        "register(StrategyDef('test_ortalama_ustu', positions,\n"
        "    {'window': {'type': 'int', 'min': 2, 'max': 100, 'step': 1, 'default': 5}}))\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    # Kayıt test bitince eski haline döner: aynı süreçte sonra çalışan testler (ör. test_batch "all") görmesin.
    from vela.strategies import registry
    monkeypatch.setattr(registry, "_REGISTRY", dict(registry._REGISTRY))
    assert load_plugins("ornek_eklentiler") == ["ortalama_ustu"]
    assert "test_ortalama_ustu" in names()
    prices = _prices()
    out = get("test_ortalama_ustu").func(prices, window=3)
    assert len(out) == len(prices) and set(out.unique()) <= {0, 1}
    assert load_plugins("ornek_eklentiler") == ["ortalama_ustu"]  # ikinci yükleme yeniden kaydetmez


def test_default_plugins_package_loads():
    """Varsayılan eklenti paketi (şimdilik boş) hatasız yüklenir."""
    assert load_plugins() == []
