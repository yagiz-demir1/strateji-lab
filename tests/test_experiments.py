"""Deney tanımı ve deney motoru testleri (G-049)."""

import json
import re

import numpy as np
import pandas as pd
import pytest

from stratlab.experiments.run import main
from stratlab.experiments.runner import run_experiment
from stratlab.experiments.spec import spec_hash, validate_spec
from stratlab.results.db import count_trials, load_experiments
from stratlab.ui.logic import run_selected

HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _wave_source(ticker, start, end):
    """Ağa çıkmayan sahte kaynak: 2018-01-01'den başlayan 1200 iş günü (≈ 4,6 yıl)."""
    dates = pd.bdate_range("2018-01-01", periods=1200)
    t = np.arange(1200)
    close = 100 + 10 * np.sin(t / 15.0) + t * 0.02
    df = pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000},
                      index=dates)
    return df[(df.index >= pd.Timestamp(start)) & (df.index < pd.Timestamp(end))]


def _shifted_source(ticker, start, end):
    """Aynı tarihler, farklı kapanışlar (veri özeti değişmeli)."""
    df = _wave_source(ticker, start, end)
    return df * 1.01


SPEC = {"asset": "TEST", "strategy": {"name": "macd"}, "start": "2018-01-01", "end": "2022-06-30",
        "cost_bps": 10}


@pytest.fixture
def run(tmp_path):
    """Geçici veritabanı ve önbellekle run_experiment."""
    db_path = str(tmp_path / "deney.sqlite")

    def _run(spec, source=_wave_source, **kwargs):
        return run_experiment(spec, db_path, source=source, cache_dir=str(tmp_path / f"cache-{id(source)}"), **kwargs)

    _run.db_path = db_path
    return _run


# --- Deney tanımı -------------------------------------------------------------------------------

def test_spec_hash_example_is_64_hex():
    """Görevdeki örnek: en kısa tanımın özeti 64 karakterlik onaltılık metin."""
    assert HEX64.match(spec_hash({"asset": "AAPL", "strategy": {"name": "macd"}}))


def test_validate_spec_fills_defaults():
    """Eksik alanlara sabit varsayılanlar: başlangıç 2015-01-01, bitiş final sınırı (bugüne bağlı değil, özet sabit kalır),
    maliyet 10, dönem geliştirme; stratejinin verilmeyen parametreleri varsayılanlarla yazılır."""
    spec = validate_spec({"asset": "AAPL", "strategy": {"name": "macd"}})
    assert spec["start"] == "2015-01-01"
    assert spec["end"] == "2024-11-29"
    assert spec["cost_bps"] == 10.0
    assert spec["period"] == "gelistirme"
    assert spec["strategy"]["params"] == {"fast": 12, "slow": 26, "signal": 9}


def test_spec_hash_ignores_key_order_and_equivalent_forms():
    """Anahtar sırası, 10 / 10.0 ve açıkça yazılmış varsayılan parametreler özeti değiştirmez."""
    a = {"asset": "AAPL", "strategy": {"name": "macd"}, "cost_bps": 10, "start": "2018-01-01", "end": "2022-01-01"}
    b = {"end": "2022-01-01", "start": "2018-01-01", "cost_bps": 10.0,
         "strategy": {"params": {"signal": 9, "slow": 26, "fast": 12}, "name": "macd"}, "asset": "AAPL"}
    assert spec_hash(a) == spec_hash(b)
    assert spec_hash(a) != spec_hash({**a, "cost_bps": 20})
    assert spec_hash(a) != spec_hash({**a, "strategy": {"name": "macd", "params": {"fast": 10}}})


@pytest.mark.parametrize("bad", [
    {"strategy": {"name": "macd"}},                                              # varlık yok
    {"asset": "AAPL"},                                                           # strateji yok
    {"asset": "AAPL", "strategy": {"name": "yok"}},                              # bilinmeyen strateji
    {"asset": "AAPL", "strategy": {"name": "macd"}, "renk": "mavi"},             # bilinmeyen alan
    {"asset": "AAPL", "strategy": {"name": "macd"}, "period": "test"},           # bilinmeyen dönem
    {"asset": "AAPL", "strategy": {"name": "macd", "params": {"hiz": 3}}},       # bilinmeyen parametre
    {"asset": "AAPL", "strategy": {"name": "ma_crossover", "params": {"fast": 200, "slow": 50}}},  # fast ≥ slow
    {"asset": "AAPL", "strategy": {"name": "macd"}, "start": "2022-01-01", "end": "2021-01-01"},  # ters tarih
    {"asset": "AAPL", "strategy": {"name": "macd"}, "start": "01.01.2020"},      # tarih biçimi
    {"asset": "AAPL", "strategy": {"name": "macd"}, "cost_bps": -1},             # negatif maliyet
    {"asset": "AAPL", "strategy": {"name": "macd"}, "period": "final"},          # finalde bitiş açıkça verilmeli
    {"asset": "AAPL", "strategy": {"name": "kombinasyon", "params": {"members": [{"name": "yok"}]}}},  # iç üye
    {"asset": "AAPL", "strategy": {"name": "kombinasyon", "params": {"members": []}}},  # boş üye listesi
    {"asset": "AAPL", "strategy": {"name": "kombinasyon", "params": {"method": "median", "members": [{"name": "macd"}]}}},
])
def test_validate_spec_rejects(bad):
    """Geçersiz tanımlar ValueError verir."""
    with pytest.raises(ValueError):
        validate_spec(bad)


# --- Deney motoru -------------------------------------------------------------------------------

def test_same_spec_twice_same_result_two_records(run):
    """Aynı tanım iki kez → aynı özet ve metrikler; experiments'ta 2 kayıt, trials'ta 2 'deney' denemesi."""
    first = run(SPEC)
    second = run(dict(reversed(list(SPEC.items()))))
    assert first["spec_hash"] == second["spec_hash"] and HEX64.match(first["spec_hash"])
    assert first["metrics"] == second["metrics"]
    assert first["data_hash"] == second["data_hash"] and HEX64.match(first["data_hash"])
    assert first["experiment_id"] != second["experiment_id"]

    table = load_experiments(run.db_path)
    assert len(table) == 2
    assert set(table["spec_hash"]) == {first["spec_hash"]}
    assert json.loads(table["spec"].iloc[0]) == first["spec"]
    assert table["sharpe"].iloc[0] == pytest.approx(first["metrics"]["Sharpe Oranı"])
    assert count_trials(run.db_path, "gelistirme") == 2


def test_result_contents(run):
    """Sonuçta metrikler, al-tut metrikleri, fazla getiri istatistikleri, kod sürümü ve deneme numarası var."""
    res = run(SPEC)
    for key in ("Toplam Getiri", "Sharpe Oranı", "En Büyük Düşüş", "İşlem Sayısı", "İsabet Oranı"):
        assert key in res["metrics"]
    assert set(res["bench_metrics"]) == {"Toplam Getiri", "Sharpe Oranı", "En Büyük Düşüş"}
    assert set(res["excess"]) == {"sr_daily", "skew", "kurt"}
    assert isinstance(res["trial_id"], int)
    assert res["code_version"] == "bilinmiyor" or re.match(r"^[0-9a-f]{40}(\+degisiklik)?$", res["code_version"])
    assert res["period"] == "gelistirme"
    json.dumps(res, allow_nan=False)  # sonuç geçerli JSON (NaN/sonsuz yok)


def test_development_period_respects_cutoff(run, monkeypatch):
    """Sabit final sınırı (G-045) uygulanır: geliştirme deneyinin son günü sınırdan önce."""
    monkeypatch.setenv("STRATLAB_HOLDOUT_START", "2021-01-04")
    res = run({**SPEC, "end": "2022-06-30"})
    assert res["last_date"] < "2021-01-04"
    assert res["n_days"] == len(pd.bdate_range("2018-01-01", "2021-01-03"))  # 2021-01-01 Cuma dahil


def test_data_hash_depends_on_data(run):
    """Farklı fiyat verisi → farklı veri özeti; tanım özeti aynı."""
    a, b = run(SPEC), run(SPEC, source=_shifted_source)
    assert a["spec_hash"] == b["spec_hash"]
    assert a["data_hash"] != b["data_hash"]


def test_registry_path_matches_classic_path(tmp_path):
    """Kayıt sistemiyle kurulan strateji eski yoldaki (STRATEGIES) sonuçla aynı."""
    common = dict(ticker="TEST", start="2018-01-01", end="2022-06-30", cost_bps=10, source=_wave_source,
                  cache_dir=str(tmp_path / "c"), period="gelistirme")
    classic = run_selected(strategy="macd", **common)
    registry = run_selected(strategy="macd", strategy_spec={"name": "macd", "params": {}}, **common)
    assert classic["metrics"] == registry["metrics"]


def test_combination_and_rule_specs_run(run):
    """Kombinasyon ve kural tanımları çalışır; tek üyeli ortalama kombinasyon üyenin kendisiyle aynı sonucu verir."""
    single = run({**SPEC, "strategy": {"name": "kombinasyon",
                                       "params": {"method": "average", "members": [{"name": "macd"}]}}})
    plain = run(SPEC)
    assert single["metrics"] == pytest.approx(plain["metrics"])
    assert single["spec_hash"] != plain["spec_hash"]

    combo = run({**SPEC, "strategy": {"name": "kombinasyon", "params": {
        "method": "vote", "members": [{"name": "macd"}, {"name": "rsi_reversion"}, {"name": "bollinger_breakout"}],
        "gate": {"name": "kural", "params": {
            "entry": {"left": {"name": "close"}, "op": ">", "right": {"name": "sma", "params": {"window": 50}}},
            "exit": {"left": {"name": "close"}, "op": "<", "right": {"name": "sma", "params": {"window": 50}}}}}}}})
    assert combo["n_days"] > 0
    assert load_experiments(run.db_path)["strategy"].tolist() == ["kombinasyon", "macd", "kombinasyon"]


def test_final_requires_permission(run):
    """İzinsiz final deneyi ValueError verir ve hiçbir şey kaydedilmez; izinle çalışır ve 'final' denemesi sayılır."""
    spec = {**SPEC, "period": "final", "end": "2022-06-30"}
    with pytest.raises(ValueError):
        run(spec)
    assert count_trials(run.db_path, "final") == 0

    res = run(spec, allow_final=True)
    assert res["period"] == "final"
    assert count_trials(run.db_path, "final") == 1


def test_cli_writes_valid_json(tmp_path, capsys):
    """Komut satırı sonucu geçerli JSON olarak yazar; hatalı tanımda 1 döner."""
    spec_path = tmp_path / "deney.json"
    spec_path.write_text(json.dumps(SPEC), encoding="utf-8")
    db_path = tmp_path / "sonuclar.sqlite"
    code = main(["--spec", str(spec_path), "--db", str(db_path), "--cache-dir", str(tmp_path / "c")],
                source=_wave_source)
    assert code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["spec_hash"] == spec_hash(SPEC)
    assert len(load_experiments(str(db_path))) == 1

    spec_path.write_text(json.dumps({**SPEC, "period": "final"}), encoding="utf-8")
    assert main(["--spec", str(spec_path), "--db", str(db_path)], source=_wave_source) == 1
    assert "final" in capsys.readouterr().err.lower()
