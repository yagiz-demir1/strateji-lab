"""G-145: sert hareket açıklaması (bilinen neden / haber / sosyal medya / açıklanamadı) ve "ilişki değişti mi"."""

import json

import numpy as np
import pandas as pd
import pytest

from vela.causal import sharp

ENDEKS = "close:XU100.IS"


def _panel(n=900, seed=0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2023-01-02", periods=n)
    data = {}
    for column in (ENDEKS, "close:BZ=F", "close:USDTRY=X"):
        data[column] = 100 * np.cumprod(1 + rng.normal(0, 0.01, n))
    data["faiz:TRY"] = 40.0
    data["olay:tcmb_faiz"] = 0.0
    data["olay:jp_tufe"] = 0.0
    return pd.DataFrame(data, index=days)


def _shock(panel, column, day, size):
    """`day` günü `column`'a `size` getiri ekler (sonraki günler aynı oranda kayar)."""
    out = panel.copy()
    out.loc[day:, column] = out.loc[day:, column] * (1 + size)
    return out


def _headline(i, title, published, first_seen=None, source="tcmb_basin"):
    return {"id": f"h{i}", "source": source, "title": title, "url": f"https://ornek/{i}",
            "published_utc": published, "first_seen_utc": first_seen or published}


# --- sert hareket -------------------------------------------------------------------------------------------------

def test_sharp_moves_found_with_past_only_threshold():
    panel = _panel()
    day = panel.index[700]
    shocked = _shock(panel, ENDEKS, day, -0.08)
    moves = sharp.sharp_moves(shocked, ENDEKS)
    hit = [m for m in moves if m["date"] == day.strftime("%Y-%m-%d")]
    assert hit and hit[0]["direction"] == "down" and hit[0]["return"] < -0.05
    assert all(pd.Timestamp(m["date"]) >= panel.index[252] for m in moves)  # ilk yıl eşik yok
    share = len(moves) / (len(panel) - 253)
    assert share < 0.08  # iki uçta %2'şer: yaklaşık %4
    # sonraki veri önceki günleri değiştirmez
    early = sharp.sharp_moves(shocked.loc[:panel.index[650]], ENDEKS)
    assert early == [m for m in moves if pd.Timestamp(m["date"]) <= panel.index[650]]


# --- bilinen neden ------------------------------------------------------------------------------------------------

def test_known_causes_calendar_rate_and_driver_moves():
    panel = _panel()
    day = panel.index[700]
    prev = panel.index[699]
    shocked = _shock(panel, ENDEKS, day, -0.08)
    shocked.loc[day, "olay:tcmb_faiz"] = 1.0
    shocked.loc[day, "olay:jp_tufe"] = 1.0  # Japonya TÜFE BIST için ilgili sayılmaz
    shocked.loc[day:, "faiz:TRY"] = 45.0
    shocked = _shock(shocked, "close:BZ=F", prev, 0.12)  # petrol bir gün önce sert
    causes = sharp.known_causes(shocked, ENDEKS, day)
    kinds = {c["kind"] for c in causes}
    assert {"takvim", "faiz", "petrol"} <= kinds
    assert "kur" not in kinds
    assert "olay:jp_tufe" not in {c["column"] for c in causes}
    assert all(c["column"] != ENDEKS for c in causes)
    # petrolün kendi sert hareketinde petrol kendi nedeni sayılmaz
    assert "petrol" not in {c["kind"] for c in sharp.known_causes(shocked, "close:BZ=F", prev)}


# --- haber adayları ve model etiketi --------------------------------------------------------------------------------

def test_headline_candidates_are_between_previous_and_this_close():
    # BIST kapanışı 18:10 İstanbul = 15:10 UTC
    start, end = sharp.headline_window("close:XU100.IS", "2026-12-10", "2026-12-09")
    assert start == pd.Timestamp("2026-12-09 15:10", tz="UTC") and end == pd.Timestamp("2026-12-10 15:10", tz="UTC")
    rows = [_headline(1, "PPK faiz kararı", "2026-12-10T11:00:00+00:00"),
            _headline(2, "Kapanıştan sonra", "2026-12-10T16:00:00+00:00"),
            _headline(3, "Dünkü kapanıştan önce", "2026-12-09T10:00:00+00:00"),
            _headline(4, "Yayın zamanı yok", "", first_seen="2026-12-10T09:00:00+00:00")]
    found = sharp.candidate_headlines(rows, start, end)
    assert [h["id"] for h in found] == ["h1", "h4"]


def test_model_can_only_cite_candidate_headlines():
    moves = [{"date": "2026-12-10", "column": ENDEKS, "return": -0.05, "direction": "down",
              "headlines": [_headline(1, "PPK faizi 5 puan artırdı", "2026-12-10T11:00:00+00:00"),
                            _headline(2, "EIA haftalık rapor", "2026-12-10T12:00:00+00:00", source="eia")]},
             {"date": "2026-12-11", "column": ENDEKS, "return": 0.04, "direction": "up", "headlines": []}]
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        return "```json\n" + json.dumps([{"move": 1, "headline_ids": ["h1", "h9"], "reason": "Faiz artışı"},
                                         {"move": 2, "headline_ids": ["h2"], "reason": "uydurma"}]) + "\n```"

    labels = sharp.label_with_model(moves, ask)
    assert "PPK faizi 5 puan artırdı" in prompts[0] and "veri" in prompts[0].lower()
    assert labels[0]["headline_ids"] == ["h1"] and labels[0]["reason"] == "Faiz artışı"
    assert labels[0]["dropped"] == ["h9"]
    assert labels[1]["headline_ids"] == []  # adayı olmayan harekete başlık atanamaz


def test_explain_categories():
    panel = _panel()
    news_day, known_day, quiet_day, old_day = panel.index[760], panel.index[700], panel.index[800], panel.index[600]
    shocked = panel
    for day, size in ((news_day, -0.08), (known_day, -0.08), (quiet_day, 0.08), (old_day, 0.08)):
        shocked = _shock(shocked, ENDEKS, day, size)
    shocked.loc[known_day, "olay:tcmb_faiz"] = 1.0
    archive_start = panel.index[740]
    rows = [_headline(0, "arşiv başladı", f"{archive_start.date()}T08:00:00+00:00"),
            _headline(1, "Merkez bankası sürpriz kararı", f"{news_day.date()}T10:00:00+00:00")]

    def ask(prompt):
        return json.dumps([{"move": i + 1, "headline_ids": ["h1"], "reason": "sürpriz karar"} for i in range(20)])

    result = sharp.explain(shocked, ENDEKS, headlines=rows, ask=ask, drivers={})  # rastgele sürücüler karışmasın
    by_date = {m["date"]: m for m in result["moves"]}
    news = by_date[news_day.strftime("%Y-%m-%d")]
    assert news["category"] == "haber" and news["headlines"][0]["url"] == "https://ornek/1"
    assert by_date[known_day.strftime("%Y-%m-%d")]["category"] == "bilinen neden"
    assert by_date[quiet_day.strftime("%Y-%m-%d")]["category"] == "açıklanamadı"
    old = by_date[old_day.strftime("%Y-%m-%d")]
    assert old["category"] == "açıklanamadı" and "arşiv" in old["news_note"]
    assert all(m["social_media"] == "veri yok" for m in result["moves"])
    assert 0 < result["base_known"] < 0.05  # sıradan günlerde tek takvim olayı: taban oran düşük
    assert result["share_known"] > result["base_known"]
    json.dumps(result)


# --- ilişki değişti mi ---------------------------------------------------------------------------------------------

def _chain_panel(link_until=None, n=5000, seed=0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2004-01-01", periods=n)
    strength = np.full(n, 0.9)
    if link_until:
        strength[days >= pd.Timestamp(link_until)] = 0.0
    a, b, c = (rng.normal(0, 0.01, n) for _ in range(3))
    b[1:] += strength[1:] * 0.01 * np.sign(a[:-1])
    c[1:] += strength[1:] * 0.01 * np.sign(b[:-1])
    return pd.DataFrame({"close:A": 100 * np.cumprod(1 + a), "close:B": 100 * np.cumprod(1 + b),
                         "close:C": 100 * np.cumprod(1 + c)}, index=days)


SPEC = {"cause": {"column": "close:A", "direction": "down", "quantile": 0.1},
        "steps": [{"column": "close:B", "direction": "down", "lag": [1, 1]},
                  {"column": "close:C", "direction": "down", "lag": [1, 1]}]}


def test_relation_change_detects_break_and_stability():
    broken = sharp.relation_change(_chain_panel(link_until="2013-01-01"), SPEC, "2013-01-01")
    assert broken["status"] == "değişti" and broken["before"]["p_chain"] > broken["after"]["p_chain"]
    stable = sharp.relation_change(_chain_panel(), SPEC, "2013-01-01")
    assert stable["status"] == "değişmedi"
    late = sharp.relation_change(_chain_panel(), SPEC, "2023-03-01")
    assert late["status"] == "belirsiz"
    json.dumps(broken)


# --- inceleme sonrası kenar durumlar -------------------------------------------------------------------------------

def test_relevance_for_commodities_and_fx_and_previous_day_event():
    assert "jp_" not in sharp.relevant("close:BZ=F")[0] and "fed_" in sharp.relevant("close:BZ=F")[0]
    assert "tcmb_" in sharp.relevant("close:USDTRY=X")[0] and "faiz:TRY" in sharp.relevant("close:USDTRY=X")[1]
    panel = _panel()
    day, prev = panel.index[700], panel.index[699]
    shocked = _shock(panel, ENDEKS, day, -0.08)
    shocked.loc[prev, "olay:tcmb_faiz"] = 1.0  # kapanıştan sonra açıklanan karar ertesi günü etkiler
    causes = sharp.known_causes(shocked, ENDEKS, day, drivers={})
    assert causes and causes[0]["kind"] == "takvim" and "önceki işlem günü" in causes[0]["detail"]


def test_model_failure_and_bad_archive_rows_do_not_break_explain():
    panel = _panel()
    day = panel.index[760]
    shocked = _shock(panel, ENDEKS, day, -0.08)
    shocked.loc[day, "olay:tcmb_faiz"] = 1.0
    rows = [_headline(1, "Karar", f"{day.date()}T10:00:00+00:00"),
            {"id": "bozuk", "source": "x", "title": "?", "url": "", "published_utc": "", "first_seen_utc": "bilinmiyor"}]

    def ask(prompt):
        raise RuntimeError("kota doldu")

    result = sharp.explain(shocked, ENDEKS, headlines=rows, ask=ask, drivers={})
    assert "kota" in result["label_error"]
    move = [m for m in result["moves"] if m["date"] == day.strftime("%Y-%m-%d")][0]
    assert move["category"] == "bilinen neden" and move["headlines"][0]["id"] == "h1"
    assert "ortasında" in move["news_note"]  # arşiv bu günün penceresinde başladı


def test_model_answer_with_string_id_and_duplicate_move():
    moves = [{"date": "2026-12-10", "column": ENDEKS, "return": -0.05, "direction": "down",
              "headlines": [_headline(1, "Karar", "2026-12-10T11:00:00+00:00")]}]
    answer = json.dumps([{"move": 1, "headline_ids": "h1", "reason": "karar"},
                         {"move": 1, "headline_ids": [], "reason": "yok"}])
    labels = sharp.label_with_model(moves, lambda prompt: answer)
    assert labels[0]["headline_ids"] == ["h1"] and labels[0]["reason"] == "karar"


def _clustered_null_chain(seed, n=3000):
    """Bağ ve değişim yok; ama olaylar kümelenir ve iki düğüm de kalıcı (faiz gibi uzun dönemli) seridir."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2004-01-01", periods=n)
    flag = np.zeros(n)
    for start in np.flatnonzero(rng.random(n) < 0.01):
        flag[start:start + 15] = rng.random(len(flag[start:start + 15])) < 0.5
    cols = {"olay:E": flag}
    for name in ("Y", "Z"):
        regime = np.sign(np.sin(np.arange(n) / rng.uniform(40, 90) + rng.uniform(0, 6)))
        cols[f"faiz:{name}"] = np.cumsum(np.where(rng.random(n) < 0.8, regime * 0.25, 0.0))
    return pd.DataFrame(cols, index=days)


CLUSTER_SPEC = {"cause": {"column": "olay:E"},
                "steps": [{"column": "faiz:Y", "direction": "up", "lag": [1, 1]},
                          {"column": "faiz:Z", "direction": "up", "lag": [1, 1]}]}


def test_relation_change_keeps_false_alarms_low_when_events_cluster_and_nodes_persist():
    """Kümelenme düzeltmesi (G-147'nin bu teste uygulanması): eski iki oran testi burada ~%22 "değişti" diyordu."""
    results = [sharp.relation_change(_clustered_null_chain(seed), CLUSTER_SPEC, "2009-12-01") for seed in range(30)]
    assert sum(r["status"] == "değişti" for r in results) / len(results) <= 0.10
    assert all(r["before"]["design_effect"] >= 1 and r["after"]["design_effect"] >= 1 for r in results)


def test_uk_and_japan_series_count_their_own_policy_rate_as_relevant():
    """G-426: LSE ve Tokyo için BoE / BoJ faizi de ilgili nedendir (önce yerel faiz, sonra ABD)."""
    assert sharp.RELEVANT["LSE"][1] == ("faiz:GBP", "faiz:USD") and sharp.RELEVANT["TSE"][1] == ("faiz:JPY", "faiz:USD")
    assert "faiz:GBP" in sharp.relevant("close:GBPUSD=X")[1] and "faiz:JPY" in sharp.relevant("close:USDJPY=X")[1]
