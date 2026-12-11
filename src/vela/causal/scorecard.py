"""Nedensellik YZ karnesi (G-169, Yağız 11.12): öneri kaynağına göre sonuçlar.

Soru: Gemini'nin önerdiği zincirler, otomatik taramanın ve kullanıcının kendi zincirlerinin yanında daha sık mı
şanstan ayrılıyor? Her kaynak için:
1. **Deneme:** ailedeki ölçülen p-değerleri (taramada taranan her aday dahil). p'si olmayan (yetersiz örnek) ayrı sayılır.
2. **Geçen:** bugünkü bütün aileyle Benjamini-Hochberg'den geçenler (yeni denemeler eşiği yükseltir).
3. **Destekleniyor:** bugünkü hükmü "destekleniyor" olan satırlar (bulmada geçti ve doğrulamada tuttu).
4. **İleri test:** kayıttan sonraki olaylarla durum sayıları (tutuyor / tutmuyor / bekliyor / hata).

Karşılaştırma: Gemini'nin geçme oranı taramanınkinden büyük mü (tek yönlü Fisher kesin testi). İki kaynakta da en az
`MIN_TRIALS` ölçülen deneme yoksa yapılmaz. Gemini'nin geçmişteki başarısı ezberden olabilir: asıl ölçü ileri testtir.
Karne modele gösterilmez (doğrulama sonucu içerir).
"""

from __future__ import annotations

import math

from vela.causal import sharp, trials

SOURCES = ("gemini", "arama", "hipotez")
NAMES = {"gemini": "Gemini", "arama": "Tarama", "hipotez": "Senin zincirlerin", "diger": "Diğer"}
FORWARD = ("tutuyor", "tutmuyor", "bekliyor", "hata")
MIN_TRIALS = 20
ALPHA = 0.05
NOTE = ("Gemini geçmiş piyasayı eğitiminden biliyor olabilir: bulma ve doğrulamadaki başarısı ezberden gelebilir. "
        "Asıl ölçü ileri testtir (kayıttan sonraki olaylar).")


def _source(row: dict) -> str:
    source = row.get("source")
    return source if source in SOURCES else "diger"


def _empty(source: str) -> dict:
    return {"source": source, "name": NAMES[source], "trials": 0, "unmeasured": 0, "passed": 0, "pass_rate": None,
            "supported": 0, "forward": {status: 0 for status in FORWARD}}


def _pct(value: float) -> str:
    return f"%{value * 100:.1f}".replace(".", ",")


def _compare(gemini: dict, search: dict) -> dict:
    if gemini["trials"] < MIN_TRIALS or search["trials"] < MIN_TRIALS:
        return {"p_value": None,
                "text": f"Karşılaştırma için iki kaynakta da en az {MIN_TRIALS} ölçülen deneme gerekir "
                        f"(Gemini {gemini['trials']}, tarama {search['trials']})."}
    p = sharp._fisher_greater(gemini["passed"], gemini["trials"], search["passed"], search["trials"])
    rates = f"Gemini {_pct(gemini['pass_rate'])}, tarama {_pct(search['pass_rate'])}"
    p_text = f"{p:.3f}".replace(".", ",")
    if p < ALPHA:
        text = f"Gemini'nin önerileri şans düzeltmesinden taramadakilerden daha sık geçiyor ({rates}; p = {p_text})."
    else:
        text = f"Gemini ile tarama arasındaki fark şanstan ayrılmıyor ({rates}; p = {p_text})."
    return {"p_value": p, "text": text}


def scorecard(register: trials.Register, forward_rows: list[dict], q: float = trials.Q) -> dict:
    """Kaynak başına karne. `forward_rows`: `forward.check_all` sonucu (boş olabilir)."""
    rows = register.all()
    pvalues, owners = trials._family(rows)
    passed, _ = trials.benjamini_hochberg(pvalues, q)
    cards = {source: _empty(source) for source in (*SOURCES, "diger")}
    for p, owner, ok in zip(pvalues, owners, passed):
        card = cards[_source(rows[owner]) if owner is not None else "arama"]
        if p is None or math.isnan(p):
            card["unmeasured"] += 1
            continue
        card["trials"] += 1
        card["passed"] += bool(ok)
    for row in trials.fdr_table(register, q):
        if row.get("verdict_now") == "destekleniyor":
            cards[_source(row)]["supported"] += 1
    for row in forward_rows:
        status = row.get("status")
        if status in FORWARD:
            cards[_source(row)]["forward"][status] += 1
    for card in cards.values():
        card["pass_rate"] = card["passed"] / card["trials"] if card["trials"] else None
    shown = [cards[s] for s in SOURCES]
    other = cards["diger"]
    if other["trials"] or other["unmeasured"] or any(other["forward"].values()):
        shown.append(other)
    return {"rows": shown, "comparison": _compare(cards["gemini"], cards["arama"]), "note": NOTE,
            "min_trials": MIN_TRIALS}
