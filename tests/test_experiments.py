"""Deney tanımı, deney motoru ve komut satırı arayüzü testleri (G-049, G-057).

Testler internete çıkmaz: fiyatlar sahte kaynaktan gelir. conftest.py STRATLAB_HOLDOUT_START'ı boş yapar,
yani final dönemi kayan son 2 yıldır; sahte veri bu yüzden 2 yıldan uzun (2015–2020).
"""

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
    """Belirlenimci (tohumlu) rastgele yürüyüş; aynı varlık her zaman aynı fiyatları verir."""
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


# --- Deney tanımı ve özet ---------------------------------------------------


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


def test_old_spec_hash_unchanged_by_new_default_fields():
    """G-057 alanları varsayılandayken özete girmez: eski deney kayıtlarının özeti aynı kalır (Claude, inceleme)."""
    assert spec_hash({"asset": "AAPL", "strategy": {"name": "macd"}}) == (
        "b2ab4ff668107eb7cd55451e134ccc17123960691f12cafaf54eff8889699e0f")
    assert spec_hash({**BASE_SPEC, "execution": "close", "borrow_bps": 0}) == spec_hash(BASE_SPEC)
    assert spec_hash({**BASE_SPEC, "execution": "next_open"}) != spec_hash(BASE_SPEC)
    assert spec_hash({**BASE_SPEC, "borrow_bps": 25}) != spec_hash(BASE_SPEC)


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
        {**BASE_SPEC, "execution": "yarin"},
        {**BASE_SPEC, "borrow_bps": -1},
        {**BASE_SPEC, "borrow_bps": "50"},
    ],
)
def test_validate_spec_rejects_invalid_definitions(spec):
    with pytest.raises(ValueError):
        validate_spec(spec)


# --- Deney motoru -----------------------------------------------------------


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
    assert result["metrics"]["İşlem Sayısı"] >= 0
    assert result["metrics"]["Sharpe Oranı"] is None or isinstance(result["metrics"]["Sharpe Oranı"], float)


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
    with sqlite3.connect(run.db_path) as conn:
        sources = conn.execute("SELECT source FROM trials").fetchall()
    assert sources == [("deney",), ("deney",)]


def test_open_end_uses_today_but_keeps_hash(run):
    result = run({"asset": "TEST", "strategy": {"name": "macd"}})
    assert result["spec"]["end"] is None
    assert result["end_used"] == pd.Timestamp.today().strftime("%Y-%m-%d")
    assert result["spec_hash"] == spec_hash({"asset": "TEST", "strategy": {"name": "macd"}})


# --- Komut satırı -----------------------------------------------------------


def test_cli_prints_valid_json(tmp_path, capsys):
    spec_file = tmp_path / "deney.json"
    spec_file.write_text(json.dumps(COMBINATION_SPEC), encoding="utf-8")
    db_path = tmp_path / "sonuclar.sqlite"
    code = experiment_main(
        ["--spec", str(spec_file), "--db", str(db_path), "--cache-dir", str(tmp_path / "cache")],
        source=fake_source,
    )
    assert code == 0

    def reject_constant(name):
        raise ValueError(f"Geçersiz JSON sabiti: {name}")

    output = json.loads(capsys.readouterr().out, parse_constant=reject_constant)
    assert output["spec_hash"] == spec_hash(COMBINATION_SPEC)
    assert output["trial_id"] >= 1


def test_cli_reports_error_as_json(tmp_path, capsys):
    spec_file = tmp_path / "deney.json"
    spec_file.write_text(json.dumps({**BASE_SPEC, "period": "final"}), encoding="utf-8")
    code = experiment_main(["--spec", str(spec_file), "--db", str(tmp_path / "s.sqlite")], source=fake_source)
    assert code == 1
    assert "hata" in json.loads(capsys.readouterr().err)
