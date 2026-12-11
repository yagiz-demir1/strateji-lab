"""Ortak neden (karıştırıcı) kontrolü (G-173, Yağız 11.12, yapay zeka 4. madde).

Soru: "A olduktan sonra B, sonra C oldu" bağını, aslında hepsini aynı anda etkileyen üçüncü bir şey (Z: küresel risk
iştahı, dolar endeksi, ABD faizi…) mi üretiyor? Kontrol:
1. Z'nin **sert günü**: kendi son bir yılının |getiri| en uç %10'u (eşik sadece geçmişten; `olay:` sütununda bayrağın
   kendisi). X olayı o gün ya da bir önceki işlem günü Z sert hareket ettiyse "Z'li olay" sayılır.
2. Zincirin doğrudan yolu (`chain.run_chain`, `exclude`) Z'li olaylar çıkarılarak yeniden ölçülür. Taban oran aynı kalır.
3. Hüküm (her Z için, Bonferroni: α / Z sayısı): temiz olay < 30 → `yetersiz`; temiz olaylarda yol hâlâ tabandan
   yüksek ve p < α/k → `ilişki sürüyor`; değilse → `ortak neden olabilir`. Bütün Z'ler birlikte çıkarılınca da ölçülür.
4. Zincirin bu dönemde olayı 30'dan azsa `yetersiz`; zaten anlamlı değilse (fark ≤ 0 ya da p ≥ α) kontrol yapılmaz: `zincir anlamlı değil`.

Bu bir **deneme değildir**: tarif değişmez, kayda girmez, FDR ailesini büyütmez; aynı zincirin sağlamlık kontrolüdür.
Gemini aday Z önerebilir (`propose_confounders`): model sadece zinciri ve mekanizmayı görür, hiçbir sonucu görmez;
öneri listedeki sütunlarla sınırlıdır ve en çok `MAX_PROPOSED` tanedir. Kontrolün kendisini motor yapar. Varsayılan
adaylar yapay zekasız gelir (`DEFAULTS`). Ortak neden çıkarılınca bağın sürmesi nedenselliği kanıtlamaz; sadece bu
adayların açıklamadığını gösterir.
"""

from __future__ import annotations

import json
from collections.abc import Callable

import pandas as pd

from vela.causal import chain, propose, sharp

TAIL = 0.10
WINDOW = 252
ALPHA = 0.05
MIN_SAMPLE = 30
MAX_PROPOSED = 3
MAX_CONFOUNDERS = 6
# Yapay zekasız varsayılan adaylar: küresel risk iştahı, oynaklık, dolar, ABD faizi (tabloda olanlar).
DEFAULTS = ("close:^GSPC", "close:^VIX", "close:DX-Y.NYB", "close:^TNX")
CONFOUNDER_SCHEMA = {"type": "array", "items": {"type": "object", "properties": {
    "column": {"type": "string"}, "reason": {"type": "string"}}, "required": ["column", "reason"]}}
NOTE = ("Ortak neden kontrolü: adayın sert hareket ettiği gün (ya da bir önceki gün) başlayan olaylar çıkarılıp yol "
        "yeniden ölçüldü. Bu yeni bir deneme değildir. Bağın sürmesi nedenselliği kanıtlamaz; sadece bu adayların "
        "açıklamadığını gösterir.")


def flags(panel: pd.DataFrame, column: str, *, tail: float = TAIL, window: int = WINDOW) -> pd.Series:
    """Z'nin sert günü ya da ertesi işlem günü (True). Eşik sadece geçmişten; o gün kapanışta bilinir."""
    if column.startswith("olay:"):
        hit = panel[column].fillna(0) > 0.5
    else:
        size = sharp._returns(panel, column).abs()
        past = size.dropna()
        threshold = past.rolling(window, min_periods=window).quantile(1 - tail).shift(1).reindex(size.index)
        hit = (size >= threshold) & threshold.notna()
    return (hit | hit.shift(1, fill_value=False)).rename(column)


def chain_columns(spec: dict) -> set[str]:
    columns = {spec["cause"]["column"]}
    for item in spec.get("steps") or []:
        columns.add(item["column"])
        if item.get("market"):
            columns.add(item["market"])
    return columns


def default_confounders(panel: pd.DataFrame, spec: dict) -> list[str]:
    used = chain_columns(spec)
    return [c for c in DEFAULTS if c in panel.columns and c not in used]


def _ok(direct: dict, alpha: float) -> bool:
    lift, p = direct.get("lift"), direct.get("p_analytic")
    return lift is not None and p is not None and lift == lift and p == p and lift > 0 and p < alpha


def _verdict(direct: dict, alpha: float) -> str:
    if direct["n"] < MIN_SAMPLE:
        return "yetersiz"
    return "ilişki sürüyor" if _ok(direct, alpha) else "ortak neden olabilir"


def _brief(direct: dict) -> dict:
    return {k: direct.get(k) for k in ("n", "p_chain", "base_rate", "lift", "p_analytic", "ci")}


def check(panel: pd.DataFrame, spec: dict, confounders: list[str], *, period=None, alpha: float = ALPHA,
          reasons: dict[str, str] | None = None) -> dict:
    """Zinciri her aday Z için Z'li olaylar çıkarılarak yeniden ölçer. Döner: original, confounders, all_removed."""
    missing = [c for c in confounders if c not in panel.columns]
    if missing:
        raise ValueError(f"Tabloda yok: {', '.join(missing)}")
    columns = list(dict.fromkeys(c for c in confounders if c not in chain_columns(spec)))[:MAX_CONFOUNDERS]
    original = chain.run_chain(panel, spec, period=period)["direct"]
    base = {"spec": spec, "period": list(period) if period else None, "original": _brief(original),
            "confounders": [], "all_removed": None, "alpha_each": alpha / max(len(columns), 1), "note": NOTE}
    if not columns:
        return {**base, "verdict": "aday yok"}
    if original["n"] < MIN_SAMPLE:
        return {**base, "verdict": "yetersiz"}
    if not _ok(original, alpha):
        return {**base, "verdict": "zincir anlamlı değil"}
    each = alpha / len(columns)
    masks, rows = {}, []
    for column in columns:
        masks[column] = flags(panel, column)
        direct = chain.run_chain(panel, spec, period=period, exclude=masks[column])["direct"]
        rows.append({"column": column, "reason": (reasons or {}).get(column), **_brief(direct),
                     "share": 1 - direct["n"] / original["n"] if original["n"] else None,
                     "verdict": _verdict(direct, each)})
    union = pd.concat(masks.values(), axis=1).fillna(False).any(axis=1)
    together = chain.run_chain(panel, spec, period=period, exclude=union)["direct"]
    all_removed = {**_brief(together), "share": 1 - together["n"] / original["n"], "verdict": _verdict(together, each)}
    verdict = "ortak neden olabilir" if any(r["verdict"] == "ortak neden olabilir" for r in rows) or \
        all_removed["verdict"] == "ortak neden olabilir" else \
        ("yetersiz" if all_removed["verdict"] == "yetersiz" else "ilişki sürüyor")
    return {**base, "confounders": rows, "all_removed": all_removed, "alpha_each": each, "verdict": verdict}


def build_prompt(spec: dict, mechanism: str, guide: propose.Guide) -> str:
    used = chain_columns(spec)
    columns = "\n".join(f"{title}:\n" + "\n".join(f"- {c} ({desc})" for c, desc in items if c not in used)
                        for title, items in guide.items())
    path = " → ".join([f"{spec['cause']['column']} {spec['cause'].get('direction', '')}"] +
                      [f"{s['column']} {s['direction']} (gecikme {s['lag'][0]}–{s['lag'][1]} gün)" for s in spec["steps"]])
    return f"""Sen bir makroekonomi ve piyasa araştırmacısısın. Aşağıdaki nedensellik zincirinin bütün halkalarını
aynı anda etkileyebilecek ORTAK NEDENLERİ (karıştırıcı değişkenleri) arıyorsun. Bir istatistik motoru, önerdiğin
serinin sert hareket ettiği günleri çıkarıp zinciri yeniden ölçecek. Sonucu tahmin etme; sadece ekonomik gerekçesi
güçlü en çok {MAX_PROPOSED} seri öner. Zincirdeki serileri önerme.

Zincir: {path}
Mekanizma: {mechanism or "(yazılmamış)"}

Cevap biçimi: JSON liste, her eleman {{"column": "<listeden sütun>", "reason": "<tek cümle Türkçe gerekçe>"}}.

Kullanılabilir sütunlar:
{columns}
"""


def propose_confounders(spec: dict, mechanism: str, guide: propose.Guide,
                        ask: Callable[..., str]) -> tuple[list[dict], list[dict]]:
    """Gemini'den aday ortak nedenler. Döner: (geçerli [{column, reason}], reddedilenler [{item, reason}])."""
    allowed = {c for items in guide.values() for c, _ in items}
    used = chain_columns(spec)
    prompt = build_prompt(spec, mechanism, guide)
    try:
        import inspect
        accepts = "schema" in inspect.signature(ask).parameters
    except (TypeError, ValueError):
        accepts = False
    text = ask(prompt, schema=CONFOUNDER_SCHEMA) if accepts else ask(prompt)
    blocks = propose._blocks(text)
    items = []
    for block in blocks:
        try:
            data = json.loads(block)
        except ValueError:
            continue
        items.extend(data if isinstance(data, list) else [data])
    proposed, rejected = [], []
    for item in items:
        column = item.get("column") if isinstance(item, dict) else None
        reason = str(item.get("reason") or "").strip() if isinstance(item, dict) else ""
        if not isinstance(column, str) or column not in allowed:
            rejected.append({"item": item, "reason": "listede olmayan sütun"})
        elif column in used:
            rejected.append({"item": item, "reason": "zincirin kendi serisi"})
        elif not reason:
            rejected.append({"item": item, "reason": "gerekçe yok"})
        elif column in {p["column"] for p in proposed} or len(proposed) >= MAX_PROPOSED:
            rejected.append({"item": item, "reason": "tekrar ya da fazla öneri"})
        else:
            proposed.append({"column": column, "reason": reason[:300]})
    if not items:
        rejected.append({"item": (text or "")[:300], "reason": "cevapta JSON liste yok"})
    return proposed, rejected
