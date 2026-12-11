"""Nedensellik zinciri karnesi (G-205, Yağız 11.12): geçmiş hüküm ve ileri sonuç tek tabloda.

Her ileri kayıt (`forward.check_all` satırı) bir satırdır; geçmiş hüküm deneme kaydından (`trials.fdr_table`,
`verdict_now`) deneme numarasıyla eklenir.

Sonuç:
- `erken`: kayıttan sonra 30'dan az olay (ya da şans testi yapılamıyor). Hüküm verilmez, aileye girmez.
- `tutuyor`: yazıldığı yönde (fark > 0) ve bütün hükümlü ileri kayıtlarla Benjamini-Hochberg q < `Q`.
- `zayif`: tek başına p < `ALPHA` ve yazıldığı yönde ama düzeltmeden geçemiyor (çok zincir izlenince şansla tutan).
- `tutmuyor`: diğerleri. `hata`: ölçülemedi (seri tabloda yok vb.).

Özet: hükümlü zincirlerde tek başına tutma oranı, ilişki yokken şansla beklenen oranla (`ALPHA / 2`, çift yönlü testin
yazılan yarısı) tek yönlü binom testiyle karşılaştırılır. Kayıtlar aynı piyasa günlerini paylaşır: bağımsız değiller,
p yaklaşık okunmalı.
"""

from __future__ import annotations

import math

import pandas as pd

from vela.causal import sharp, step, trials

ALPHA = 0.05
Q = trials.Q
MIN_GROUP = 10
NOTE = ("Zincirler aynı piyasa günlerini paylaşır, birbirinden bağımsız değildir: özet p yaklaşık okunmalı. "
        "\"Zayıf\": tek başına anlamlı ama izlenen bütün zincirlerle düzeltilince şans sınırının içinde.")


def _pct(value: float) -> str:
    return f"%{value * 100:.1f}".replace(".", ",")


def _num(value: float) -> str:
    return "<0,001" if 0 < value < 0.001 else f"{value:.3f}".replace(".", ",")


def _days(start: str | None, today: str | None) -> int | None:
    if not start or not today:
        return None
    start_ts, today_ts = pd.Timestamp(start), pd.Timestamp(today)
    return 0 if start_ts > today_ts else len(pd.bdate_range(start_ts, today_ts))


def _binom_tail(k: int, n: int, p: float) -> float:
    """P(X ≥ k), X ~ Binom(n, p)."""
    return float(min(1.0, sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))))


def _decided(row: dict) -> bool:
    p = row.get("p_value")
    return row.get("status") in ("tutuyor", "tutmuyor") and p is not None and not math.isnan(float(p))


def _held_alone(row: dict, alpha: float) -> bool:
    """Tek başına tutuyor: yazıldığı yönde ve p < alpha (düzeltmesiz; şans oranı alpha/2 ile karşılaştırılır)."""
    return (row.get("lift") or 0) > 0 and row.get("p_value") is not None and row["p_value"] < alpha


def _summary(rows: list[dict], alpha: float) -> dict:
    decided = [row for row in rows if row["result"] in ("tutuyor", "zayif", "tutmuyor")]
    n = len(decided)
    held_raw = sum(_held_alone(row, alpha) for row in decided)
    chance = alpha / 2
    out = {"tracked": len(rows), "early": sum(row["result"] == "erken" for row in rows),
           "errors": sum(row["result"] == "hata" for row in rows), "decided": n, "held_raw": held_raw,
           "held": sum(row["result"] == "tutuyor" for row in rows), "chance_rate": chance, "expected": n * chance,
           "rate": None, "low": None, "high": None, "p_value": None}
    if not n:
        out["text"] = "Henüz hükmü verilen zincir yok: her zincirin kayıttan sonra en az 30 olayı olmalı."
        return out
    p = _binom_tail(held_raw, n, chance)
    out["rate"] = held_raw / n
    out["low"], out["high"] = step.wilson(held_raw, n)
    out["p_value"] = p
    head = (f"Hükmü verilen {n} zincirden {held_raw} tanesi tek başına tutuyor ({_pct(held_raw / n)}); ilişki yokken şansla "
            f"beklenen {_pct(chance)} (yaklaşık {n * chance:.1f} zincir)".replace(".", ","))
    if p < alpha:
        out["text"] = f"{head}. Fark şanstan ayrılıyor (p = {_num(p)})."
    else:
        out["text"] = f"{head}. Fark şanstan ayrılmıyor (p = {_num(p)})."
    return out


def _past_vs_forward(rows: list[dict], alpha: float) -> dict:
    groups = {"supported": {"decided": 0, "held": 0}, "other": {"decided": 0, "held": 0}}
    for row in rows:
        if row["result"] not in ("tutuyor", "zayif", "tutmuyor"):
            continue
        group = groups["supported" if row.get("past") == "destekleniyor" else "other"]
        group["decided"] += 1
        group["held"] += _held_alone(row, alpha)
    for group in groups.values():
        group["rate"] = group["held"] / group["decided"] if group["decided"] else None
    a, b = groups["supported"], groups["other"]
    out = {**groups, "p_value": None}
    if a["decided"] < MIN_GROUP or b["decided"] < MIN_GROUP:
        out["text"] = (f"Geçmişte desteklenen zincirlerin ileride daha sık tutup tutmadığını sınamak için iki grupta da "
                       f"en az {MIN_GROUP} hükümlü zincir gerekir (desteklenen {a['decided']}, diğer {b['decided']}).")
        return out
    p = sharp._fisher_greater(a["held"], a["decided"], b["held"], b["decided"])
    rates = f"desteklenen {_pct(a['rate'])}, diğer {_pct(b['rate'])}"
    out["p_value"] = p
    if p < alpha:
        out["text"] = f"Geçmişte desteklenen zincirler ileride daha sık tutuyor ({rates}; p = {_num(p)})."
    else:
        out["text"] = f"Geçmişteki destek ileriyi öngörmüyor: fark şanstan ayrılmıyor ({rates}; p = {_num(p)})."
    return out


def card(fdr_rows: list[dict], forward_rows: list[dict], *, today: str | None = None, alpha: float = ALPHA,
         q: float = Q) -> dict:
    """Zincir karnesi. `fdr_rows`: `trials.fdr_table`; `forward_rows`: `forward.check_all`; `today`: tablonun son günü."""
    past = {row.get("id"): row.get("verdict_now") for row in fdr_rows}
    family = [i for i, row in enumerate(forward_rows) if _decided(row)]
    _, adjusted = trials.benjamini_hochberg([float(forward_rows[i]["p_value"]) for i in family], q)
    q_by_index = dict(zip(family, adjusted))
    rows = []
    for i, row in enumerate(forward_rows):
        q_value = q_by_index.get(i)
        status = row.get("status")
        if status == "hata":
            result = "hata"
        elif q_value is None:
            result = "erken"
        elif (row.get("lift") or 0) > 0 and q_value < q:
            result = "tutuyor"
        elif _held_alone(row, alpha):
            result = "zayif"
        else:
            result = "tutmuyor"
        trial_id = row.get("trial_id")
        rows.append({**row, "past": past.get(trial_id) if trial_id is not None else None,
                     "days": _days(row.get("start"), today), "q_value": q_value, "result": result})
    rows = trials._clean(rows)
    return {"rows": rows, "summary": _summary(rows, alpha), "past_vs_forward": _past_vs_forward(rows, alpha),
            "family": len(family), "note": NOTE}
