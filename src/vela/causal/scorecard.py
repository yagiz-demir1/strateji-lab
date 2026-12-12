"""Nedensellik YZ karnesi (G-172, Yağız 11.12): öneri kaynağına göre sonuçlar.

Soru: Gemini'nin önerdiği zincirler, otomatik taramanın ve kullanıcının kendi zincirlerinin yanında daha sık mı
şanstan ayrılıyor? Her kaynak için:
1. **Deneme:** kayıttaki ölçülen zincirler (bulma p'si olan satırlar). p'si olmayan (yetersiz örnek) "ölçülemeyen"
   sayılır. Taramanın hızlı taradığı tek adımlı adaylar (`screened`) ayrı gösterilir: aileye girerler ama zincir
   değildirler; karşılaştırmaya katılırlarsa tarama haksız yere zayıf görünür.
2. **Geçen:** bugünkü bütün aileyle Benjamini-Hochberg'den geçenler (yeni denemeler eşiği yükseltir).
3. **Destekleniyor:** bugünkü hükmü "destekleniyor" olan satırlar (bulmada geçti ve doğrulamada tuttu).
4. **İleri test:** kayıttan sonraki olaylarla durum sayıları (tutuyor / tutmuyor / bekliyor / hata).
5. **Olay tahminleri** (G-425): soru kutusunun belirgin olay → hedef cevapları ayrı sayılır (`events`); zincir
   değildirler, kaynak karşılaştırmasına girmezler.

Karşılaştırma: Gemini zincirlerinin geçme oranı taramanın ölçtüğü zincirlerinkinden büyük mü (tek yönlü Fisher kesin testi). İki kaynakta da en az
`MIN_TRIALS` ölçülen deneme yoksa yapılmaz. Gemini'nin geçmişteki başarısı ezberden olabilir: asıl ölçü ileri testtir.
Karne modele gösterilmez (doğrulama sonucu içerir).
"""

from __future__ import annotations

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
            "supported": 0, "screened": 0, "forward": {status: 0 for status in FORWARD}}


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


def _events(event_rows: list[dict] | None) -> dict:
    """Olay tahminleri (G-425): zincir değildirler, kaynak satırlarına karışmaz; ayrı sayılır."""
    counts = {status: 0 for status in FORWARD}
    for row in event_rows or []:
        if row.get("status") in counts:
            counts[row["status"]] += 1
    return {"claims": len(event_rows or []), "available": event_rows is not None, "forward": counts}


def scorecard(register: trials.Register, forward_rows: list[dict] | None, q: float = trials.Q,
              event_rows: list[dict] | None = None) -> dict:
    """Kaynak başına karne. `forward_rows`: `forward.check_all` sonucu; None: ileri test ölçülmedi (tablo yok).
    `event_rows`: `forward.check_events` sonucu (olay tahminleri; `events` altında ayrı döner)."""
    rows = register.all()
    cards = {source: _empty(source) for source in (*SOURCES, "diger")}
    for row in rows:
        card = cards[_source(row)]
        card["screened"] += len(row.get("screened_p") or [])
        if "spec" in row and row.get("p_discovery") is None:  # zincir satırı ama örnek yetersiz
            card["unmeasured"] += 1
    for row in trials.fdr_table(register, q):  # p'si olan zincir satırları, bugünkü aileyle
        card = cards[_source(row)]
        card["trials"] += 1
        card["passed"] += bool(row.get("passed"))
        card["supported"] += row.get("verdict_now") == "destekleniyor"
    for row in forward_rows or []:
        status = row.get("status")
        if status in FORWARD:
            cards[_source(row)]["forward"][status] += 1
    for card in cards.values():
        card["pass_rate"] = card["passed"] / card["trials"] if card["trials"] else None
    shown = [cards[s] for s in SOURCES]
    other = cards["diger"]
    if other["trials"] or other["unmeasured"] or other["screened"] or any(other["forward"].values()):
        shown.append(other)
    return {"rows": shown, "comparison": _compare(cards["gemini"], cards["arama"]), "note": NOTE,
            "min_trials": MIN_TRIALS, "forward_available": forward_rows is not None, "events": _events(event_rows)}
