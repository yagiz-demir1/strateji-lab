"""G-205: nedensellik zinciri karnesi (geçmiş hüküm ve ileri sonuç tek tabloda, çoklu deneme düzeltmesiyle)."""

import pytest

from vela.causal import chain_card


def _fwd(i, p, *, n=60, lift=0.1, status=None, trial_id=None, source="gemini", start="2026-01-01"):
    if status is None:
        status = "bekliyor" if n < 30 else ("tutuyor" if lift > 0 and p < 0.05 else "tutmuyor")
    return {"id": i, "trial_id": trial_id, "source": source, "label": f"z{i}", "start": start, "status": status,
            "n": n, "p_chain": 0.3, "base_rate": 0.2, "lift": lift, "p_value": p}


def test_empty_card_has_no_test():
    card = chain_card.card([], [], today="2026-12-11")
    assert card["rows"] == [] and card["summary"]["decided"] == 0 and card["summary"]["p_value"] is None
    assert card["past_vs_forward"]["p_value"] is None


def test_row_joins_past_verdict_and_counts_business_days():
    fdr = [{"id": 7, "verdict_now": "destekleniyor"}]
    rows = chain_card.card(fdr, [_fwd(1, 0.001, trial_id=7, start="2026-12-07")], today="2026-12-11")["rows"]
    row = rows[0]
    assert row["past"] == "destekleniyor" and row["trial_id"] == 7
    assert row["days"] == 5  # 7..11 Aralık: 5 iş günü
    assert row["result"] == "tutuyor" and row["q_value"] == pytest.approx(0.001)
    assert chain_card.card([], [_fwd(1, 0.001, start="2026-12-14")], today="2026-12-11")["rows"][0]["days"] == 0


def test_results_early_weak_held_not_held_error():
    forward = [_fwd(1, 0.01, n=10), _fwd(2, 1e-6), _fwd(3, 0.5), _fwd(4, 0.01, lift=-0.1),
               {"id": 5, "source": "gemini", "start": "2026-01-01", "status": "hata", "error": "yok"}]
    forward += [_fwd(10 + k, 0.9) for k in range(40)]  # aile büyür: 0,03 tek başına geçer, düzeltmede geçemez
    forward.append(_fwd(99, 0.03))
    by_id = {row["id"]: row for row in chain_card.card([], forward, today="2026-12-11")["rows"]}
    assert by_id[1]["result"] == "erken" and by_id[1]["q_value"] is None  # az örnek aileye girmez
    assert by_id[2]["result"] == "tutuyor"
    assert by_id[3]["result"] == "tutmuyor"
    assert by_id[4]["result"] == "tutmuyor"  # anlamlı ama ters yönde
    assert by_id[5]["result"] == "hata"
    assert by_id[99]["status"] == "tutuyor" and by_id[99]["result"] == "zayif"


def test_summary_compares_with_chance():
    forward = [_fwd(k, 1e-6) for k in range(5)] + [_fwd(10 + k, 0.8) for k in range(15)] + [_fwd(50, 0.2, n=5)]
    summary = chain_card.card([], forward, today="2026-12-11")["summary"]
    assert summary["tracked"] == 21 and summary["early"] == 1 and summary["decided"] == 20
    assert summary["held_raw"] == 5 and summary["held"] == 5 and summary["rate"] == pytest.approx(0.25)
    assert summary["low"] < 0.25 < summary["high"]
    assert summary["chance_rate"] == pytest.approx(0.025) and summary["expected"] == pytest.approx(0.5)
    assert summary["p_value"] < 0.001 and "şanstan" in summary["text"]
    by_chance = chain_card.card([], [_fwd(k, 0.8) for k in range(20)] + [_fwd(30, 0.01)], today="2026-12-11")
    assert by_chance["summary"]["p_value"] > 0.05


def test_past_vs_forward_needs_ten_per_group():
    fdr = [{"id": k, "verdict_now": "destekleniyor" if k < 12 else "desteklenmiyor"} for k in range(24)]
    few = [_fwd(k, 1e-6, trial_id=k) for k in range(9)] + [_fwd(20 + k, 0.8, trial_id=12 + k) for k in range(12)]
    part = chain_card.card(fdr, few, today="2026-12-11")["past_vs_forward"]
    assert part["p_value"] is None and "en az 10" in part["text"] and part["supported"]["decided"] == 9
    many = [_fwd(k, 1e-6, trial_id=k) for k in range(12)] + [_fwd(20 + k, 0.8, trial_id=12 + k) for k in range(12)]
    part = chain_card.card(fdr, many, today="2026-12-11")["past_vs_forward"]
    assert part["supported"]["held"] == 12 and part["other"]["held"] == 0 and part["p_value"] < 0.001


def test_tiny_p_is_written_as_less_than():
    summary = chain_card.card([], [_fwd(k, 1e-9) for k in range(20)], today="2026-12-11")["summary"]
    assert "p = <0,001" in summary["text"] and "0,000" not in summary["text"]
