"""Nedensellik zinciri: X → Y₁ → Y₂ → … (2–5 adım), üç okumayla (G-141).

Zincir tarifi (`spec`, JSON'a uygun):
    {"cause": {"column": "close:BZ=F", "direction": "down", "quantile": 0.1, "window": 252, "kind": "return"},
     "steps": [{"column": "close:USDTRY=X", "direction": "down", "lag": [1, 1], "market": null, "threshold": 0.0},
               {"column": "close:THYAO.IS", "direction": "up", "lag": [1, 3], "market": "XU100.IS"}]}
`cause` `step.event`'in olayıdır (getirinin uç dilimi ya da `olay:` bayrağı). Her adım bir hareket: düğümün `lag=(a, b)`
penceresindeki getirisi (dış seride farkı) `direction` yönünde mi. Kapanışlar düzeltilmiş olduğu için düzey kuralı yok.

Üç okuma, çünkü tek sayı yanıltır:
1. `steps` (adım adım): her adım kendi başına ölçülür. 2. adımdan itibaren olay, bir önceki düğümün **koşulsuz**
   hareketidir (`move_event`: önceki adımın sonucu, pencere bittiği güne taşınmış; o gün bilinen veriyle). Böylece
   "B düştükten sonra C ne yaptı" sorusu, A'dan bağımsız, bütün günlerde cevaplanır (n büyük).
2. `markov` (çarpım): adım olasılıklarının çarpımı. "Her adım sadece bir öncekine bağlı" varsayımı; A'nın C'ye B'den
   geçmeyen bir yolu varsa yanılır.
3. `direct` (doğrudan gözlenen yol): A olduktan sonra B gerçekten beklenen yönde gittiğinde C'nin olasılığı
   (`p_last`) ve bütün yolun A'dan sonra gerçekleşme olasılığı (`p_chain`). `survivors`: her aşamada yolda kalan
   olay sayısı. n hızla düşer; `yetersiz` ayrı işaretlenir.

`suspicious`: doğrudan okumanın %95 aralığı Markov çarpımını kapsamıyorsa (ya da bir okuma yetersizse) zincir
şüphelidir: ya ara düğüm gerçek aracı değil ya da örnek az. Öngörü gücü nedensellik değildir (`note`).
"""

from __future__ import annotations

import pandas as pd

from vela.causal import step

MIN_STEPS, MAX_STEPS = 2, 5
NOTE = ("Öngörü gücü nedensellik değildir: ortak bir üçüncü neden (ör. küresel risk iştahı) aynı sırayı üretebilir. "
        "p-değerleri henüz çoklu deneme düzeltmesinden geçmedi.")


def _step_args(item: dict) -> dict:
    lag = tuple(int(v) for v in item.get("lag", (1, 1)))
    return {"lag": lag, "direction": item.get("direction", "up"), "threshold": float(item.get("threshold", 0.0)),
            "market": item.get("market") or None}


def move_event(panel: pd.DataFrame, column: str, *, direction: str = "up", lag: tuple[int, int] = (1, 1),
               threshold: float = 0.0, market: str | None = None) -> pd.Series:
    """Düğümün koşulsuz hareketi, pencerenin bittiği güne yazılmış: D gününde "D−b+a−1 → D arası `direction` yönde" mi.

    `step.outcome` D'ye D'den sonraki pencereyi yazar (ileriye bakar, sonuç ölçmek için doğru); burada aynı seri b gün
    ileri kaydırılır ki D'de sadece D'ye kadar bilinen veri kullanılsın (bir sonraki adımın olayı olacak).
    """
    out = step.outcome(panel, column, lag=lag, direction=direction, threshold=threshold, market=market)
    return out.shift(lag[1]).rename(column)


def _cause_event(panel: pd.DataFrame, cause: dict) -> pd.Series:
    return step.event(panel, cause["column"], direction=cause.get("direction", "down"),
                      quantile=float(cause.get("quantile", 0.1)), window=int(cause.get("window", 252)),
                      kind=cause.get("kind", "return"))


def run_chain(panel: pd.DataFrame, spec: dict) -> dict:
    """Zinciri üç okumayla ölçer; sonuç JSON'a uygun sözlüktür."""
    steps = list(spec.get("steps") or [])
    if not MIN_STEPS <= len(steps) <= MAX_STEPS:
        raise ValueError(f"Zincir {MIN_STEPS}–{MAX_STEPS} adım olmalı; {len(steps)} verildi")
    cause = spec["cause"]
    outcomes = [step.outcome(panel, item["column"], **_step_args(item)) for item in steps]

    # 1) adım adım: ilk olay X'in kendisi, sonrakiler bir önceki düğümün koşulsuz hareketi
    events = [_cause_event(panel, cause)]
    for item in steps[:-1]:
        events.append(move_event(panel, item["column"], **_step_args(item)))
    step_results, offset = [], 0
    for index, (ev, out, item) in enumerate(zip(events, outcomes, steps)):
        result = step.stats(ev, out)
        result.update({"column": item["column"], "lag": list(_step_args(item)["lag"]), "direction": _step_args(item)["direction"],
                       "market": _step_args(item)["market"], "offset": offset})
        step_results.append(result)
        offset += _step_args(item)["lag"][1]

    # 2) çarpım (Markov)
    p_markov = 1.0
    for result in step_results:
        p_markov *= result["p_cond"]

    # 3) doğrudan yol: X günü D; i. adımın penceresi D + (önceki b'lerin toplamı) gününden başlar.
    # `aligned[i]`: D'ye, D+offset gününden başlayan pencerenin sonucunu yazar. Bütün yol `span` gün sürer; olaylar
    # bu aralıkla seyreltilir ki aynı yol iki kez sayılmasın.
    aligned, offset = [], 0
    for out, item in zip(outcomes, steps):
        aligned.append(out.shift(-offset))
        offset += _step_args(item)["lag"][1]
    span = offset
    whole = aligned[0]
    for shifted in aligned[1:]:
        whole = (whole * shifted).where(whole.notna() & shifted.notna())
    direct = step.stats(events[0], whole, spacing=span)
    survivors, on_path = [], events[0]  # her aşamada yolda kalan olay sayısı (ilk sayı: X olayları)
    for shifted in aligned:
        stage = step.stats(on_path, shifted, spacing=span)
        survivors.append(stage["n"])
        on_path = (on_path * shifted).where(on_path.notna() & shifted.notna())
    direct.update({"p_chain": direct.pop("p_cond"), "p_last": stage["p_cond"], "n_last": stage["n"],
                   "p_value_last": stage["p_value"], "survivors": survivors, "span": span})

    low, high = direct["ci"]
    yetersiz = any(result["yetersiz"] for result in step_results) or direct["yetersiz"]
    suspicious = yetersiz or not (low <= p_markov <= high)
    return {
        "spec": spec,
        "steps": step_results,
        "markov": {"p_chain": p_markov, "assumption": "her adım sadece bir öncekine bağlı"},
        "direct": direct,
        "suspicious": suspicious,
        "yetersiz": yetersiz,
        "note": NOTE,
    }
