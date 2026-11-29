"""Deney tanımı, deney motoru ve komut satırı arayüzü testleri (G-049, G-057)."""

import json
import sqlite3

import numpy as np
import pandas as pd
import pytest

from stratlab.experiments.run import main as experiment_main
from stratlab.experiments.runner import run_experiment
from stratlab.experiments.spec import spec_hash, validate_spec
from stratlab.results.db import count_trials


def fake_source(ticker, start, end):
    """Belirlenimci (tohumlu) rastgele yürüyüş."""
    dates = pd.bdate_range("2015-01-01", "2020-12-31")
    dates = dates[(dates >= pd.Timestamp(start)) & (dates < pd.Timestamp(end))]
    seed = sum(ord(ch) for ch in ticker)
    steps = np.random.default_rng(seed).normal(0.0003, 0.01, len(dates))
    close = pd.Series(100 * np.exp(np.cumsum(steps)), index=dates)
    return pd.DataFrame(
        {"open": close, "high": close * 1.01, "low": close * 0.99, "close": close, "volume": 1000},
        index=dates,
    )


BASE_SPEC = {"asset": "TEST", "strategy": {"name": "macd"}, "start": "2015-01-01", "end": "2021-01-01"}

COMBINATION_SPEC = {
    "asset": "TEST",
    "start": "2015-01-01",
    "end": "2021-01-01",
    "strategy": {
        "name": "kombinasyon",
        "params": {
            "method": "vote",
            "members": [
                {"name": "macd"},
                {"name": "ma_crossover", "params": {"fast": 20, "slow": 100}},
                {"name": "rsi_reversion"},
            ],
        },
    },
}


@pytest.fixture
def run(tmp_path):
    """Geçici veritabanı ve önbellekle deney çalıştıran yardımcı."""
    db_path = str(tmp_path / "sonuclar.sqlite")

    def _run(spec, **kwargs):
        return run_experiment(spec, db_path, source=fake_source, cache_dir=str(tmp_path / "cache"), **kwargs)

    _run.db_path = db_path
    return _run


def test_spec_hash_example_is_64_hex_characters():
    value = spec_hash({"asset": "AAPL", "strategy": {"name": "macd"}})
    assert len(value) == 64
    assert all(ch in "0123456789abcdef" for ch in value)


def test_spec_hash_ignores_key_order():
    reordered = {
        "end": "2021-01-01",
        "strategy": {"params": COMBINATION_SPEC["strategy"]["params"], "name": "kombinasyon"},
        "start": "2015-01-01",
        "asset": "TEST",
    }
    assert spec_hash(reordered) == spec_hash(COMBINATION_SPEC)


def test_spec_hash_same_with_explicit_defaults():
    explicit = {**BASE_SPEC, "cost_bps": 10, "period": "gelistirme", "strategy": {"name": "macd", "params": {}}}
    assert spec_hash(explicit) == spec_hash(BASE_SPEC)


def test_spec_hash_changes_when_definition_changes():
    assert spec_hash({**BASE_SPEC, "cost_bps": 20}) != spec_hash(BASE_SPEC)


def test_validate_spec_fills_defaults_without_todays_date():
    spec = validate_spec({"asset": "AAPL", "strategy": {"name": "macd"}})
    assert spec == {
        "asset": "AAPL",
        "strategy": {"name": "macd", "params": {}},
        "start": "2015-01-01",
        "end": None,
        "cost_bps": 10.0,
        "period": "gelistirme",
        "cash": True,
        "execution": "close",
        "borrow_bps": 0.0,
    }


@pytest.mark.parametrize(
    "spec",
    [
        {**BASE_SPEC, "strategy": {"name": "olmayan_strateji"}},
        {**BASE_SPEC, "yanlis_alan": 1},
        {**BASE_SPEC, "period": "hepsi"},
        {**BASE_SPEC, "strategy": {"name": "macd", "parametre": {}}},
        {**BASE_SPEC, "strategy": {"name": "kombinasyon", "params": {"members": [{"name": "olmayan"}]}}},
        {**BASE_SPEC, "strategy": {"name": "ma_crossover", "params": {"fast": 0}}},
        {**BASE_SPEC, "start": "tarih-degil"},
        {**BASE_SPEC, "end": "2014-01-01"},
        {"strategy": {"name": "macd"}},
        {**BASE_SPEC, "borrow_bps": -1},
        {**BASE_SPEC, "execution": "invalid"},
    ],
)
def test_validate_spec_rejects_invalid_definitions(spec):
    with pytest.raises(ValueError):
        validate_spec(spec)


def test_same_spec_twice_gives_same_hash_metrics_and_two_records(run):
    first = run(BASE_SPEC)
    second = run(dict(reversed(list(BASE_SPEC.items()))))
    assert first["spec_hash"] == second["spec_hash"]
    assert first["metrics"] == second["metrics"]
    assert first["data_hash"] == second["data_hash"]
    with sqlite3.connect(run.db_path) as conn:
        rows = conn.execute("SELECT spec_hash, period FROM experiments").fetchall()
    assert rows == [(first["spec_hash"], "gelistirme")] * 2


def test_experiment_record_has_traceability_fields(run):
    result = run(BASE_SPEC)
    with sqlite3.connect(run.db_path) as conn:
        row = conn.execute(
            "SELECT created_at, spec, spec_hash, code_version, data_hash, period, metrics FROM experiments"
        ).fetchone()
    created_at, spec, s_hash, version, d_hash, period, metrics = row
    assert created_at and created_at == result["created_at"]
    assert json.loads(spec) == validate_spec(BASE_SPEC)
    assert s_hash == spec_hash(BASE_SPEC)
    assert version and isinstance(version, str)
    assert len(d_hash) == 64
    assert period == "gelistirme"
    assert json.loads(metrics) == result["metrics"]


def test_result_includes_benchmark_and_excess_stats(run):
    result = run(BASE_SPEC)
    assert set(result["bench_metrics"]) == {
        "Toplam Getiri", "Yıllık Getiri", "Yıllık Volatilite", "Sharpe Oranı", "En Büyük Düşüş",
    }
    assert result["bench_metrics"]["Toplam Getiri"] == pytest.approx(result["metrics"]["Al-tut Toplam Getiri"])
    assert set(result["excess_stats"]) == {"ex_sr_daily", "ex_ret_skew", "ex_ret_kurt", "n_days"}
    assert result["excess_stats"]["n_days"] > 0


def test_data_hash_depends_on_prices_not_strategy(run):
    macd = run(BASE_SPEC)
    other_strategy = run({**BASE_SPEC, "strategy": {"name": "ma_crossover"}})
    other_asset = run({**BASE_SPEC, "asset": "BASKA"})
    assert macd["data_hash"] == other_strategy["data_hash"]
    assert macd["data_hash"] != other_asset["data_hash"]


def test_combination_spec_runs(run):
    result = run(COMBINATION_SPEC)
    assert result["spec"]["strategy"]["name"] == "kombinasyon"


def test_rule_spec_runs(run):
    spec = {
        **BASE_SPEC,
        "strategy": {
            "name": "kural",
            "params": {
                "entry": {"left": {"name": "rsi", "params": {"window": 14}}, "op": "<", "right": 30},
                "exit": {"left": {"name": "rsi", "params": {"window": 14}}, "op": ">", "right": 70},
            },
        },
    }
    assert run(spec)["metrics"]["İşlem Sayısı"] >= 0


def test_final_period_requires_permission(run):
    with pytest.raises(ValueError):
        run({**BASE_SPEC, "period": "final"})
    assert count_trials(run.db_path, "final") == 0
    result = run({**BASE_SPEC, "period": "final"}, allow_final=True)
    assert result["period"] == "final"
    assert count_trials(run.db_path, "final") == 1


def test_each_experiment_counts_as_trial(run):
    run(BASE_SPEC)
    run(COMBINATION_SPEC)
    assert count_trials(run.db_path, "gelistirme") == 2
