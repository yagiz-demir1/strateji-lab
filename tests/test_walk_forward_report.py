"""G-241: walk-forward (kayan pencere) raporu: ayarlanabilir pencereler, genişleyen pencere, birleşik test eğrisi,
verim oranı ve olasılıklar. Seçim sadece eğitim verisine bakar (geleceğe bakma yok)."""

import json
import math

import numpy as np
import pandas as pd
import pytest

from vela.validation.code_sweep import sweep_report
from vela.validation.walkforward import beat_probability, walk_forward_report, walk_forward_splits


def series(years: int = 8, seed: int = 1) -> pd.Series:
    index = pd.bdate_range("2015-01-01", f"{2015 + years - 1}-12-31", name="date")
    returns = np.random.default_rng(seed).normal(0.0004, 0.01, len(index))
    return pd.Series(100.0 * np.exp(np.cumsum(returns)), index=index)


def candidates(close: pd.Series) -> list[dict]:
    """Üç aday: hep içeride (al-tut), hep dışarıda, gün aşırı içeride."""
    long = close / close.iloc[0]
    flat = pd.Series(1.0, index=close.index)
    alternate = (1 + close.pct_change().fillna(0) * (np.arange(len(close)) % 2)).cumprod()
    return [{"params": {"p": "long"}, "_equity": long}, {"params": {"p": "flat"}, "_equity": flat},
            {"params": {"p": "alt"}, "_equity": alternate}]


def test_splits_step_and_anchored_mode():
    dates = pd.bdate_range("2015-01-01", "2022-12-31")
    rolling = walk_forward_splits(dates, train_years=2, test_years=2, step_years=2)
    assert [(tr[0].year, tr[-1].year, te[0].year, te[-1].year) for tr, te in rolling] == [
        (2015, 2016, 2017, 2018), (2017, 2018, 2019, 2020), (2019, 2020, 2021, 2022)]
    anchored = walk_forward_splits(dates, train_years=3, test_years=1, anchored=True)
    assert [(tr[0].year, tr[-1].year, te[0].year) for tr, te in anchored] == [
        (2015, 2017, 2018), (2015, 2018, 2019), (2015, 2019, 2020), (2015, 2020, 2021), (2015, 2021, 2022)]


def test_report_windows_curve_and_settings():
    close = series(8)
    report = walk_forward_report(candidates(close), close / close.iloc[0], train_years=3, test_years=1)
    assert report["count"] == 5 and report["train_years"] == 3 and report["test_years"] == 1
    assert report["anchored"] is False
    first = report["windows"][0]
    assert (first["train_start"], first["train_end"], first["test_start"]) == ("2015-01-01", "2017-12-29", "2018-01-01")
    for key in ("train_sharpe", "test_sharpe", "train_annual", "test_annual", "test_return", "bench_return"):
        assert key in first
    # Birleşik eğri ilk eğitimin son gününde 1'den başlar, sadece test günlerini içerir
    curve = report["equity"]
    assert curve[0] == {"time": "2017-12-29", "value": 1.0}
    assert len(curve) == 1 + sum(len(close.loc[str(y)]) for y in range(2018, 2023))
    assert len(report["bench_equity"]) == len(curve)
    # Eğrinin sonu pencere getirilerinin çarpımıyla aynı
    assert curve[-1]["value"] == pytest.approx(1 + report["oos_total_return"])
    assert report["oos_total_return"] == pytest.approx(np.prod([1 + w["test_return"] for w in report["windows"]]) - 1)
    json.dumps(report)  # JSON'a yazılabilir


def test_selection_ignores_test_period_prices():
    close = series(8)
    changed = close.copy()
    changed.loc["2022"] *= np.linspace(1, 0.3, len(changed.loc["2022"]))  # son test yılı çöküyor
    chosen = [w["params"] for w in walk_forward_report(candidates(close), close / close.iloc[0])["windows"]]
    chosen2 = [w["params"] for w in walk_forward_report(candidates(changed), changed / changed.iloc[0])["windows"]]
    assert chosen == chosen2


def trend(daily: dict[int, float]) -> pd.Series:
    """Yıla göre sabit günlük getirili sermaye eğrisi (2015–2022)."""
    index = pd.bdate_range("2015-01-01", "2022-12-31", name="date")
    returns = np.array([daily[day.year] for day in index])
    return pd.Series(np.cumprod(1 + returns), index=index)


def test_efficiency_is_test_annual_over_training_annual():
    up = trend({year: 0.0006 for year in range(2015, 2023)})  # her yıl aynı kazanç: oran 1'e yakın
    report = walk_forward_report([{"params": {"p": 1}, "_equity": up}], up)
    train_mean = np.mean([w["train_annual"] for w in report["windows"]])
    assert train_mean > 0.1
    assert report["efficiency"] == pytest.approx(report["oos_annual"] / train_mean)
    assert report["efficiency"] == pytest.approx(1.0, abs=0.02)


def test_efficiency_is_none_when_training_did_not_earn():
    flat = trend({year: 0.00002 for year in range(2015, 2023)})  # yıllık ~%0,5: eşiğin altında
    report = walk_forward_report([{"params": {"p": 1}, "_equity": flat}], flat)
    assert 0 < np.mean([w["train_annual"] for w in report["windows"]]) < 0.01
    assert report["efficiency"] is None


def test_short_edge_years_are_skipped():
    close = series(8).loc["2015-12-10":]  # ilk yılda 16 gün
    walk = walk_forward_report(candidates(close), close / close.iloc[0], train_years=1, test_years=1)
    assert walk["windows"][0]["train_start"] == "2016-01-01"  # 2015'in kırıntısı eğitim sayılmadı
    close = series(8).loc[:"2022-01-20"]  # son yılda 14 gün
    walk = walk_forward_report(candidates(close), close / close.iloc[0], train_years=1, test_years=1)
    assert walk["windows"][-1]["test_start"][:4] == "2021"


def test_equity_hitting_zero_does_not_break_the_report():
    close = series(6)
    broke = close / close.iloc[0]
    broke.loc["2019-06-03":] = 0.0  # test yılında para bitiyor
    report = walk_forward_report([{"params": {"p": 1}, "_equity": broke}], close / close.iloc[0])
    json.dumps(report, allow_nan=False)
    assert report["equity"][-1]["value"] == 0.0
    assert report["sharpe_p"] is None or 0 <= report["sharpe_p"] <= 1


def test_always_long_equals_benchmark_and_probabilities_are_bounded():
    close = series(8)
    long_only = [{"params": {"p": "long"}, "_equity": close / close.iloc[0]}]
    report = walk_forward_report(long_only, close / close.iloc[0])
    assert report["oos_total_return"] == pytest.approx(report["oos_bench_return"])
    assert report["beat"] == 0 and report["beat_p"] == 1.0
    assert 0.0 <= report["sharpe_p"] <= 1.0
    assert report["sharpe_diff"] == pytest.approx(0.0)


def test_beat_probability_is_binomial_tail():
    assert beat_probability(5, 5) == pytest.approx(1 / 32)
    assert beat_probability(0, 5) == 1.0
    assert beat_probability(4, 5) == pytest.approx(6 / 32)
    assert beat_probability(0, 0) is None


def test_short_history_gives_none():
    close = series(3)
    assert walk_forward_report(candidates(close), close / close.iloc[0], train_years=3, test_years=1) is None
    assert walk_forward_report(candidates(close), close / close.iloc[0], train_years=2, test_years=1)["count"] == 1


def test_sweep_report_passes_settings():
    close = series(6)
    results = [{"params": {"p": 1}, "positions": pd.Series(1, index=close.index), "error": None},
               {"params": {"p": 0}, "positions": pd.Series(0, index=close.index), "error": None}]
    walk = sweep_report(results, close, train_years=2, test_years=2, anchored=True)["walk_forward"]
    assert (walk["train_years"], walk["test_years"], walk["anchored"], walk["count"]) == (2, 2, True, 2)
    assert [w["train_start"][:4] for w in walk["windows"]] == ["2015", "2015"]
    assert math.isfinite(walk["oos_total_return"])


# --- tarama yolu ----------------------------------------------------------------------------------------

def test_sweep_route_uses_walk_forward_settings(tmp_path):
    from fastapi.testclient import TestClient

    from tests.test_robustness import CODE, OWN, source
    from vela.web.app import create_app

    client = TestClient(create_app(source=source, store_root=tmp_path / "depo", results_db=str(tmp_path / "s.sqlite")),
                        base_url="http://127.0.0.1:8000")
    post = lambda **extra: client.post("/api/strategy/sweep", headers=OWN, json={  # noqa: E731
        "code": CODE, "symbol": "GC=F", "grid": {"n": [10, 30]}, **extra})
    assert post(train_years=0).status_code == 422 and post(test_years=4).status_code == 422
    default = post().json()["walk_forward"]
    assert (default["train_years"], default["test_years"], default["anchored"]) == (3, 1, False)
    body = post(train_years=2, test_years=2, anchored=True).json()
    walk = body["walk_forward"]
    assert (walk["train_years"], walk["test_years"], walk["anchored"]) == (2, 2, True)
    assert len({w["train_start"] for w in walk["windows"]}) == 1  # genişleyen: hep aynı başlangıç
    assert walk["equity"][0]["value"] == 1.0 and len(walk["equity"]) == len(walk["bench_equity"])
    too_long = post(train_years=10, test_years=3).json()
    assert too_long["walk_forward"] is None
    assert any("en az 13 yıllık" in note for note in too_long["notes"])
