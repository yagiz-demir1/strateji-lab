"""Sektör düzeyinde sınırlı zincir araması (G-143, nedensellik 4. parça).

Yağız'ın seçimi: önce hipotez, sonra sınırlı arama. Arama sadece sektör serilerinde yapılır; hisse sütunları aramaya
hiç girmez (hisse düzeyi sadece açık soruda, `chain.run_chain` ile).

Yöntem (ışın araması):
1. Verilen neden (ör. Brent en kötü %10) bulma döneminde olay serisine çevrilir.
2. Her sektör × yön × gecikme adayı hızlı p-değeriyle (`step.stats(permutations=0)`) taranır; en iyi `beam` aday alınır.
3. Her alınan adayın koşulsuz hareketi (`chain.move_event`) yeni olay olur ve bir sonraki adım aynı biçimde taranır,
   `depth` adıma kadar. Seçilen adaylarla `beam^depth` zincir oluşur.
4. Her zincir `trials.evaluate` ile tam ölçülür (kaydırma testi, bulma + doğrulama, FDR) ve kayda girer.
5. **Taranan her aday bir denemedir:** tarama p-değerleri tek bir arama satırında (`screened_p`) kayda yazılır ve
   FDR ailesine girer. Bu yüzden arama bilerek dar tutulur: aday sayısı arttıkça hiçbir zincir düzeltmeden geçemez.

Sonuç: `chains` (en iyi zincirler, hükümleriyle), `screened` (taranan aday sayısı), `period`.
"""

from __future__ import annotations

import pandas as pd

from vela.causal import chain, sectors, step, trials

DEFAULT_LAGS = [(1, 1), (1, 3)]
DIRECTIONS = ("up", "down")


def _candidates(panel: pd.DataFrame, lags, market_by_exchange: dict[str, str] | None) -> list[dict]:
    items = []
    for column in sectors.sector_columns(panel):
        exchange = column[len(sectors.PREFIX):].split("/", 1)[0]
        market = (market_by_exchange or {}).get(exchange)
        for direction in DIRECTIONS:
            for lag in lags:
                items.append({"column": column, "direction": direction, "lag": list(lag), "market": market})
    return items


def search(panel: pd.DataFrame, cause: dict, symbols: pd.DataFrame | None = None, *, register: trials.Register | None,
           depth: int = 2, beam: int = 3, lags=None, market_by_exchange: dict[str, str] | None = None,
           period=trials.DISCOVERY, label: str | None = None) -> dict:
    """Nedenden başlayan en iyi sektör zincirlerini arar. `symbols` verilirse sektör sütunları tabloya eklenir."""
    if not chain.MIN_STEPS <= depth <= chain.MAX_STEPS:
        raise ValueError(f"depth {chain.MIN_STEPS}–{chain.MAX_STEPS} olmalı")
    if not period:
        raise ValueError("Arama sadece bulma döneminde yapılır (period gerekli)")
    if symbols is not None and not sectors.sector_columns(panel):
        panel = sectors.add_sector_series(panel, symbols)
    lags = [tuple(l) for l in (lags or DEFAULT_LAGS)]
    candidates = _candidates(panel, lags, market_by_exchange)
    if not candidates:
        raise ValueError("Tabloda sektör serisi yok (sectors.add_sector_series)")
    outcomes = {(c["column"], c["direction"], tuple(c["lag"]), c["market"]):
                step.outcome(panel, c["column"], lag=tuple(c["lag"]), direction=c["direction"], market=c["market"])
                for c in candidates}
    screened_p: list[float] = []

    def expand(event: pd.Series, path: list[dict], used: set[str]) -> list[dict]:
        scored = []
        for c in candidates:
            if c["column"] in used:
                continue
            out = outcomes[(c["column"], c["direction"], tuple(c["lag"]), c["market"])]
            result = step.stats(event, out, permutations=0)
            if result["n"] < step.MIN_SAMPLE:
                screened_p.append(None)  # sayılır ama p'si yok (yetersiz örnek; küçük n'de p yanıltıcı)
                continue
            screened_p.append(result["p_value"])
            scored.append((result["p_value"], -abs(result["lift"]), c, result))
        scored.sort(key=lambda item: (item[0], item[1]))
        return [{"step": c, "screen": r} for _, _, c, r in scored[:beam]]

    root = chain.within(step.event(panel, cause["column"], direction=cause.get("direction", "down"),
                                   quantile=float(cause.get("quantile", 0.1)), window=int(cause.get("window", 252)),
                                   kind=cause.get("kind", "return")), period)
    paths = [([], root, {cause["column"]})]
    for _ in range(depth):
        grown = []
        for path, event, used in paths:
            for pick in expand(event, path, used):
                item = pick["step"]
                next_event = chain.within(chain.move_event(panel, item["column"], direction=item["direction"],
                                                           lag=tuple(item["lag"]), market=item["market"]), period)
                grown.append((path + [item], next_event, used | {item["column"]}))
        paths = grown
    specs = [{"cause": cause, "steps": path} for path, _, _ in paths if len(path) >= chain.MIN_STEPS]

    # Kayıt verilmediyse geçici bir kayıt: aile yine tarananlar + bu aramanın zincirleri (sonuç aynı çıkar).
    target = register if register is not None else trials.Register(_scratch_path())
    target.add({"source": "arama", "label": label, "cause": cause, "screened_p": screened_p,
                "depth": depth, "beam": beam, "chains": len(specs)})
    results = [trials.evaluate(panel, spec, target, source="arama", label=label) for spec in specs]
    results.sort(key=lambda r: (r["discovery"]["direct"]["p_value"] if r["discovery"]["direct"]["p_value"] is not None else 1.0))
    return {"cause": cause, "chains": results, "screened": len(screened_p), "period": list(period),
            "depth": depth, "beam": beam, "note": "Taranan her aday bir denemedir ve şans düzeltmesine girer."}


def _scratch_path():
    """Kayıt verilmeyen arama için geçici dosya (kapanışta silinir)."""
    import atexit
    import shutil
    import tempfile
    from pathlib import Path
    folder = tempfile.mkdtemp(prefix="vela-arama-")
    atexit.register(shutil.rmtree, folder, True)
    return Path(folder) / trials.FILE
