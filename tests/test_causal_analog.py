"""G-422: benzer olay (olay türü → hedef, üç pencere) ve benzer durum (bugüne benzeyen geçmiş günler) motoru."""

import numpy as np
import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from vela.causal import analog, events, workspace
from vela.web.app import check_own_page
from vela.web.causal_api import register_causal_routes

DAYS = pd.bdate_range("2012-01-02", periods=3600)
TARGET = "close:XYZ"
KIND = "faiz_artis:TRY"


def _panel(seed=0, effect=0.0, hikes=60):
    """Rastgele hedef; her faiz artırımı gününde hedefe `effect` kadar ek getiri."""
    rng = np.random.default_rng(seed)
    n = len(DAYS)
    ret = rng.normal(0.0003, 0.012, n)
    hike_days = np.sort(rng.choice(np.arange(300, n - 60), size=hikes, replace=False))
    ret[hike_days] += effect
    rate = np.full(n, 10.0)
    for day in hike_days:
        rate[day:] += 0.5
    panel = pd.DataFrame({TARGET: 100 * np.cumprod(1 + ret)}, index=DAYS)
    panel["faiz:TRY"] = rate
    return panel, hike_days


# --- olay → hedef ------------------------------------------------------------------------------------------------------

def test_windows_start_at_the_close_before_the_event():
    days = pd.bdate_range("2024-01-01", periods=8)
    panel = pd.DataFrame({TARGET: [100, 100, 110, 121, 121, 121, 121, 121.0]}, index=days)
    ret = analog.window_returns(panel, TARGET, 1)  # D−1 kapanışından D+1 kapanışına
    assert ret[days[2]] == pytest.approx(0.21) and ret[days[1]] == pytest.approx(0.10)
    assert np.isnan(ret[days[0]]) and np.isnan(ret[days[-1]])  # öncesi ya da sonrası yoksa boş


def test_embedded_reaction_is_found_and_fades_into_noise_at_longer_windows():
    panel, _ = _panel(effect=0.03)
    result = analog.event_effect(panel, events.library(panel), KIND, TARGET)
    reaction, week, month = result["windows"]
    assert [w["days"] for w in result["windows"]] == [1, 5, 20]
    assert reaction["verdict"] == "yukari" and reaction["n"] >= 50 and reaction["p_adjusted"] < 0.05
    assert reaction["p_up"] > reaction["base_rate"] + 0.2 and reaction["median_event"] > reaction["median_base"] + 0.02
    assert reaction["p_adjusted"] == pytest.approx(min(1.0, 3 * reaction["p_raw"]))  # üç pencere birlikte düzeltilir
    assert month["n"] <= week["n"] <= reaction["n"]  # çakışan pencereler seyreltilir
    assert result["title"] == "Politika faizi – Türkiye: artırım" and result["target"] == TARGET


def test_negative_effect_gives_down_verdict():
    panel, _ = _panel(effect=-0.03)
    reaction = analog.event_effect(panel, events.library(panel), KIND, TARGET)["windows"][0]
    assert reaction["verdict"] == "asagi" and reaction["p_up"] < reaction["base_rate"]


def test_medians_ignore_outlier_returns_from_adjusted_old_prices():
    panel, _ = _panel(effect=0.0)
    panel.iloc[:5, 0] = 1e-6  # düzeltilmiş eski fiyat sıfıra yakın: ilk pencerelerin getirisi milyonlarca kat
    reaction = analog.event_effect(panel, events.library(panel), KIND, TARGET, permutations=0)["windows"][0]
    assert abs(reaction["median_base"]) < 0.01 and abs(reaction["median_event"]) < 0.02


def test_few_events_are_insufficient_whatever_the_size():
    panel, _ = _panel(effect=0.05, hikes=12)
    result = analog.event_effect(panel, events.library(panel), KIND, TARGET)
    assert all(w["verdict"] == "yetersiz" and w["n"] < 30 for w in result["windows"])


def test_no_effect_rarely_gives_a_verdict():
    alarms = 0
    for seed in range(20):
        panel, _ = _panel(seed=seed, effect=0.0)
        windows = analog.event_effect(panel, events.library(panel), KIND, TARGET, permutations=200)["windows"]
        alarms += any(w["verdict"] in ("yukari", "asagi") for w in windows)
    assert alarms <= 2  # yanlış alarm ≤ %10 (üç pencere birlikte)


def test_unknown_type_or_target_is_an_error_and_missing_history_is_empty():
    panel, _ = _panel()
    library = events.library(panel)
    with pytest.raises(ValueError, match="tür"):
        analog.event_effect(panel, library, "uydurma:kod", TARGET)
    with pytest.raises(ValueError, match="Hedef"):
        analog.event_effect(panel, library, KIND, "close:YOK")
    empty = analog.event_effect(panel, library, "sirket:bilanco_iyi", TARGET)  # katalogda var, geçmişi yok
    assert all(w["n"] == 0 and w["verdict"] == "yetersiz" for w in empty["windows"])


# --- benzer durum ------------------------------------------------------------------------------------------------------

def _regime_panel(seed=0, strength=0.004):
    """VIX yüksekken hedef sonraki günlerde yükselir (strength > 0); VIX yavaş değişen bir seridir."""
    rng = np.random.default_rng(seed)
    n = len(DAYS)
    level = np.zeros(n)
    for i in range(1, n):
        level[i] = 0.98 * level[i - 1] + rng.normal(0, 0.2)
    vix = 20 * np.exp(0.3 * level)
    ret = rng.normal(0, 0.01, n)
    ret[1:] += strength * np.sign(level[:-1]) * (np.abs(level[:-1]) > 0.5)
    panel = pd.DataFrame({TARGET: 100 * np.cumprod(1 + ret), "close:^VIX": vix}, index=DAYS)
    panel.loc[DAYS[rng.choice(n - 200, size=80, replace=False)], TARGET] = np.nan  # hedefin tatil günleri
    return panel, level


def _high_vix_day(level, after=3000):
    return int(after + np.argmax(level[after:-30]))


def test_similar_days_are_spaced_past_only_and_exclude_recent_days():
    panel, level = _regime_panel()
    as_of = DAYS[_high_vix_day(level)]
    result = analog.similar(panel, TARGET, as_of=as_of)
    days = pd.DatetimeIndex([row["date"] for row in result["neighbors"]]).sort_values()
    position = DAYS.get_indexer(days)
    assert len(days) == analog.NEIGHBORS and (np.diff(position) >= analog.GAP).all()
    assert position.max() <= DAYS.get_loc(as_of) - analog.GAP  # son günler komşu olamaz, sonuçları bilinmeli
    assert result["as_of"] == as_of.strftime("%Y-%m-%d") and "vix" in result["state"]
    assert panel.loc[days, TARGET].notna().all()  # komşu, hedefin işlem günüdür
    assert all(row["returns"]["20"] is not None for row in result["neighbors"])  # sonucu bilinen gün
    assert all(w["n"] == analog.NEIGHBORS for w in result["windows"])


def test_forward_windows_count_trading_days_and_know_where_they_end():
    days = pd.bdate_range("2024-01-01", periods=10)
    close = [100, 110, np.nan, np.nan, 121, 133.1, np.nan, 146.41, 150, 160.0]
    returns, ends = analog._forward(pd.DataFrame({TARGET: close}, index=days), TARGET, 2)
    assert returns[0] == pytest.approx(0.21) and ends[0] == 4  # 2 işlem günü sonrası 4. satır (arada 2 tatil satırı)
    assert returns[1] == pytest.approx(0.21) and ends[1] == 5
    assert np.isnan(returns[2]) and ends[2] == 10  # tatil satırı: sonuç yok, bitiş tablonun dışında
    assert np.isnan(returns[8]) and ends[8] == 10  # sonrası henüz yok


def test_method_check_never_uses_a_window_that_ends_after_the_anchor():
    panel, level = _regime_panel()
    anchor = 2000
    panel.iloc[anchor - 25: anchor - 5, 0] = np.nan  # hedef 20 satır kapalı: önceki pencereler anchor'dan sonra biter
    forward, ends = analog._forward(panel, TARGET, 20)
    values = analog.features(panel, TARGET).to_numpy()
    by_rows = np.flatnonzero((np.arange(len(panel)) <= anchor - 20) & ~np.isnan(forward))
    assert (ends[by_rows] > anchor).any()  # satır sayarak seçilseydi sonucu henüz bilinmeyen pencere girerdi
    picked = analog._neighbors(values, anchor, ends <= anchor, anchor - analog.GAP)
    assert len(picked) == analog.NEIGHBORS and (ends[picked] <= anchor).all()


def test_similar_days_find_the_embedded_regime_effect():
    panel, level = _regime_panel(strength=0.006)
    result = analog.similar(panel, TARGET, as_of=DAYS[_high_vix_day(level)])
    month = result["windows"][-1]
    assert month["days"] == 20 and month["verdict"] == "yukari"
    assert month["p_up"] > month["base_rate"] + 0.15 and month["n"] == analog.NEIGHBORS
    assert result["reliable"] is (result["check"]["verdict"] == "işe yarıyor")  # hüküm yöntem karnesiyle okunur


def test_similar_days_do_not_look_ahead():
    panel, level = _regime_panel()
    cut = _high_vix_day(level) + 1
    whole = analog.similar(panel, TARGET, as_of=DAYS[cut - 1], check=False)
    prefix = analog.similar(panel.iloc[:cut], TARGET, check=False)
    assert whole == prefix


def test_method_check_reports_walk_forward_hit_rate_against_naive():
    panel, level = _regime_panel(strength=0.006)
    check = analog.similar(panel, TARGET, as_of=DAYS[_high_vix_day(level)])["check"]
    assert check["n"] >= 30 and check["enough"] is True
    assert 0 <= check["naive_rate"] <= 1 and check["hit_rate"] > check["naive_rate"]  # gömülü rejim etkisi yakalanır
    assert check["verdict"] in ("işe yarıyor", "kanıt yok")
    noise, _ = _regime_panel(strength=0.0)
    quiet = analog.similar(noise, TARGET)
    assert quiet["check"]["verdict"] == "kanıt yok" and quiet["reliable"] is False


def test_short_history_is_insufficient_not_an_error():
    panel, _ = _regime_panel()
    result = analog.similar(panel.iloc[:400], TARGET)
    assert all(w["verdict"] == "yetersiz" for w in result["windows"]) and result["check"]["enough"] is False


# --- API ---------------------------------------------------------------------------------------------------------------

def test_api_effect_and_analog(tmp_path, monkeypatch):
    monkeypatch.setenv("VELA_NEDENSELLIK_DIR", str(tmp_path))
    symbols = pd.DataFrame({"symbol": ["XYZ"], "exchange": ["BIST"], "sector": ["Banka"], "asset_class": ["hisse"],
                            "name": ["Örnek Şirket"]})
    work = workspace.Workspace(symbols=symbols, read_daily=lambda symbol: pd.DataFrame(), root=tmp_path)
    app = FastAPI()
    register_causal_routes(app, work=work, check_own_page=check_own_page, ask_factory=lambda: (lambda prompt: ""))
    client = TestClient(app, base_url="http://127.0.0.1")
    panel, _ = _panel(effect=0.03)
    panel.to_parquet(tmp_path / workspace.PANEL_FILE)
    effect = client.post("/api/causal/effect", json={"type": KIND, "target": TARGET}).json()
    assert effect["windows"][0]["verdict"] == "yukari" and "Örnek Şirket" in effect["label"]
    assert client.post("/api/causal/effect", json={"type": "uydurma:kod", "target": TARGET}).status_code == 400
    similar = client.post("/api/causal/analog", json={"target": TARGET}).json()
    assert len(similar["windows"]) == 2 and "check" in similar and "Örnek Şirket" in similar["label"]
    assert client.post("/api/causal/analog", json={"target": "close:YOK"}).status_code == 400
