"""G-173: ortak neden (karıştırıcı) kontrolü: olası ortak nedenin sert günleri çıkarılınca zincir sürüyor mu."""

import json

import numpy as np
import pandas as pd
import pytest

from vela.causal import chain, confound

SPEC = {"cause": {"column": "close:A", "direction": "down", "quantile": 0.1, "window": 252, "kind": "return"},
        "steps": [{"column": "close:B", "direction": "down", "lag": [1, 1], "market": None, "threshold": 0.0},
                  {"column": "close:C", "direction": "down", "lag": [1, 1], "market": None, "threshold": 0.0}]}


def _panel(common: bool, n=5000, seed=1):
    """common=True: Z (küresel şok) hem A'yı hem B, C'yi düşürür, A'nın kendi etkisi yok.
    common=False: A → B → C gerçek; Z sadece gürültü."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2001-01-01", periods=n)
    z = rng.normal(0, 0.01, n)
    shock = rng.random(n) < 0.08
    z[shock] -= 0.05
    a = rng.normal(0, 0.01, n)
    b = rng.normal(0, 0.01, n)
    c = rng.normal(0, 0.01, n)
    if common:
        a[shock] -= 0.04
        b[1:][shock[:-1]] -= 0.03
        c[2:][shock[:-2]] -= 0.03
    else:
        a_sharp = a < np.quantile(a, 0.1)
        b[1:][a_sharp[:-1]] -= 0.03
        b_down = b < 0
        c[1:][b_down[:-1]] -= 0.01
    data = {k: 100 * np.cumprod(1 + v) for k, v in {"A": a, "B": b, "C": c, "Z": z, "N": rng.normal(0, 0.01, n)}.items()}
    return pd.DataFrame({f"close:{k}": v for k, v in data.items()}, index=days)


def test_common_cause_is_detected():
    panel = _panel(common=True)
    result = confound.check(panel, SPEC, ["close:Z"])
    row = result["confounders"][0]
    assert result["original"]["lift"] > 0 and result["original"]["p_analytic"] < 0.05
    assert row["column"] == "close:Z" and row["share"] > 0.3
    assert row["verdict"] == "ortak neden olabilir"


def test_real_chain_survives_unrelated_confounder():
    panel = _panel(common=False)
    result = confound.check(panel, SPEC, ["close:N", "close:Z"])
    assert all(row["verdict"] == "ilişki sürüyor" for row in result["confounders"])
    assert result["all_removed"]["verdict"] == "ilişki sürüyor"
    assert result["alpha_each"] == pytest.approx(0.05 / 3)  # 2 aday + hepsi birlikte


def test_insufficient_and_not_significant_chain():
    panel = _panel(common=False, n=400)
    result = confound.check(panel, SPEC, ["close:Z"])
    assert result["verdict"] == "yetersiz" and result["confounders"] == []
    noise = _panel(common=False)
    noise["close:B"] = noise["close:N"]  # A'dan bağımsız seriler: yol tabandan sık değil
    noise["close:C"] = noise["close:Z"]
    flat = confound.check(noise, SPEC, ["close:Z"])
    assert flat["verdict"] == "zincir anlamlı değil"


def test_exclusion_uses_only_past_and_same_day_flags():
    panel = _panel(common=True)
    flags = confound.flags(panel, "close:Z")
    # D gününün bayrağı sadece D ve D-1'in hareketinden: D+1'i değiştirmek D'yi etkilemez
    changed = panel.copy()
    changed.iloc[3000:, changed.columns.get_loc("close:Z")] *= 0.5
    again = confound.flags(changed, "close:Z")
    assert flags.iloc[:2999].equals(again.iloc[:2999])


def test_run_chain_exclude_keeps_base_rate_and_drops_events():
    panel = _panel(common=True)
    full = chain.run_chain(panel, SPEC)
    mask = confound.flags(panel, "close:Z")
    reduced = chain.run_chain(panel, SPEC, exclude=mask)
    assert reduced["direct"]["n"] < full["direct"]["n"]
    assert reduced["direct"]["base_rate"] == pytest.approx(full["direct"]["base_rate"], abs=0.01)


def test_default_confounders_skip_chain_columns_and_missing():
    panel = _panel(common=True).rename(columns={"close:Z": "close:^GSPC"})
    found = confound.default_confounders(panel, {**SPEC, "cause": {**SPEC["cause"], "column": "close:A"}})
    assert found == ["close:^GSPC"]
    in_chain = {**SPEC, "steps": [SPEC["steps"][0], {**SPEC["steps"][1], "column": "close:^GSPC"}]}
    assert confound.default_confounders(panel, in_chain) == []


def test_gemini_proposals_are_validated():
    guide = {"Endeksler": [("close:Z", "Z"), ("close:N", "N"), ("close:A", "A")]}
    reply = json.dumps([{"column": "close:Z", "reason": "küresel şok"}, {"column": "close:YOK", "reason": "x"},
                        {"column": "close:A", "reason": "zincirde"}, {"column": "close:N", "reason": ""}])
    seen = {}

    def ask(prompt, schema=None):
        seen["prompt"], seen["schema"] = prompt, schema
        return reply

    proposed, rejected = confound.propose_confounders(SPEC, "A düşünce B düşer", guide, ask)
    assert [p["column"] for p in proposed] == ["close:Z"] and len(rejected) == 3
    assert seen["schema"] == confound.CONFOUNDER_SCHEMA and "A düşünce B düşer" in seen["prompt"]
    assert "p=" not in seen["prompt"] and "lift" not in seen["prompt"]  # model sonucu görmez


def test_lost_events_alone_do_not_mean_common_cause():
    """Gürültü aday olayların yarısını götürse de fark aynı kalıyorsa "ortak neden" denmez (sadece n azaldı)."""
    panel = _panel(common=False)
    rng = np.random.default_rng(7)
    noisy = rng.normal(0, 0.01, len(panel))
    noisy[rng.random(len(panel)) < 0.3] *= 6  # günlerin %30'u sert
    panel["close:G"] = 100 * np.cumprod(1 + noisy)
    row = confound.check(panel, SPEC, ["close:G"])["confounders"][0]
    assert row["share"] > 0.2 and row["verdict"] == "ilişki sürüyor" and row["kept"] >= confound.KEEP


def test_rarely_changing_series_does_not_flag_every_day():
    panel = _panel(common=False)
    rate = np.zeros(len(panel))
    rate[::200] = 1.0  # 200 günde bir değişen faiz
    panel["faiz:X"] = np.cumsum(rate)
    flagged = confound.flags(panel, "faiz:X")
    assert flagged.mean() < 0.05


def test_too_many_candidates_are_reported_as_skipped():
    panel = _panel(common=False)
    for i in range(confound.MAX_CONFOUNDERS + 1):
        panel[f"close:K{i}"] = panel["close:N"]
    result = confound.check(panel, SPEC, [f"close:K{i}" for i in range(confound.MAX_CONFOUNDERS + 1)])
    assert len(result["confounders"]) == confound.MAX_CONFOUNDERS and result["skipped"] == [f"close:K{confound.MAX_CONFOUNDERS}"]
