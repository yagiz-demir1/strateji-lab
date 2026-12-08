"""Nedensellik denemeleri: kayıt, Benjamini-Hochberg düzeltmesi, bulma / doğrulama dönemi ve hüküm (G-142).

Neden: bir zincir ne kadar çok denemeyle bulunduysa p-değeri o kadar az şey söyler. Bu yüzden:
1. **Her deneme kaydedilir** (`Register`, JSON satırları): kim önerdi (`hipotez`, `arama`, `gemini`), tarif, bulma ve
   doğrulama p-değerleri, hüküm. Aramada ve yapay zeka önerisinde her aday bir denemedir.
2. **Bulma dönemi** 2000–2017, **doğrulama dönemi** 2018'den bugüne (`DISCOVERY`, `CONFIRMATION`). Zincir önce bulma
   döneminde ölçülür; sonra aynı tarif, hiç değiştirilmeden, doğrulama döneminde tekrar ölçülür.
3. **Benjamini-Hochberg:** kayıttaki bütün denemelerin bulma p-değerleri birlikte düzeltilir (yanlış keşif oranı
   `q`, varsayılan 0,05). Yeni deneme eklendikçe eskilerin düzeltilmiş değeri de değişir; `fdr_table` güncel hâli verir.

Hüküm (`verdict`):
- `destekleniyor`: bulma döneminde FDR'den geçti ve doğrulama döneminde aynı yönde p < 0,05 (doğrudan yol okuması).
- `desteklenmiyor`: bulmada geçemedi, ya da doğrulamada tutmadı.
- `ters`: bulmada şans sınırının dışında ama yazıldığı yönün tersine (yol beklenenden **az** gerçekleşiyor).
- `belirsiz`: bir dönemde örnek yetersiz (n < 30) ya da doğrulama dönemi boş.
Doğrulama dönemi tek kullanımlıktır: bir tarif doğrulamada tutmadı diye değiştirilip yeniden denenirse bu yeni bir
denemedir ve kayda girer. Öngörü gücü nedensellik değildir.
"""

from __future__ import annotations

import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from vela.causal import chain, step

DISCOVERY = ("2000-01-01", "2017-12-31")
CONFIRMATION = ("2018-01-01", None)
Q = 0.05
ALPHA = 0.05
DEFAULT_DIR = Path("veri") / "nedensellik"
NOTE = ("Öngörü gücü nedensellik değildir: ortak bir üçüncü neden aynı sırayı üretebilir. Bulma p-değeri kayıttaki "
        "{n} denemeyle birlikte Benjamini-Hochberg ile düzeltildi. Doğrulama dönemi tek kullanımlıktır: tarif "
        "değişirse yeni denemedir.")
FILE = "denemeler.jsonl"


def benjamini_hochberg(pvalues: list[float], q: float = Q) -> tuple[list[bool], list[float]]:
    """Verilen sıradaki p-değerleri için (geçti mi, düzeltilmiş değer). NaN olanlar sayılmaz ve geçmez."""
    valid = [(p, i) for i, p in enumerate(pvalues) if p is not None and not math.isnan(p)]
    m = len(valid)
    passed = [False] * len(pvalues)
    adjusted = [float("nan")] * len(pvalues)
    if m == 0:
        return passed, adjusted
    ordered = sorted(valid)
    largest = 0
    for rank, (p, _) in enumerate(ordered, 1):
        if p <= rank / m * q:
            largest = rank
    running = 1.0
    for rank in range(m, 0, -1):
        p, index = ordered[rank - 1]
        running = min(running, p * m / rank)
        adjusted[index] = running
        passed[index] = rank <= largest
    return passed, adjusted


def _clean(value):
    """JSON'a uygun: NaN → None, demet → liste, pandas sayıları → Python."""
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, float) and math.isnan(value):
        return None
    if hasattr(value, "item"):
        return _clean(value.item())
    return value


class Register:
    """Deneme kaydı: her satır bir JSON nesnesi; sadece eklenir.

    Dosya her okuma ve ekleme öncesi yeniden okunur: aynı dosyaya iki yerden (program ve arama) yazılsa da numaralar
    çakışmaz ve FDR ailesi eksik kalmaz. Yarım kalmış (okunamayan) satır atlanır ve `skipped` ile sayılır.
    """

    def __init__(self, path: str | os.PathLike | None = None):
        self.path = Path(path) if path else Path(os.environ.get("VELA_NEDENSELLIK_DIR", DEFAULT_DIR)) / FILE
        self.skipped = 0
        self._rows: list[dict] = []
        self._load()

    def _load(self) -> None:
        rows, skipped = [], 0
        if self.path.exists():
            with open(self.path, encoding="utf-8") as handle:
                for line in handle:
                    if not line.strip():
                        continue
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        skipped += 1
        self._rows, self.skipped = rows, skipped

    def all(self) -> list[dict]:
        self._load()
        return list(self._rows)

    def count(self) -> int:
        return len(self.all())

    def add(self, record: dict) -> dict:
        self._load()
        row = _clean(dict(record))
        row.setdefault("id", max([r.get("id") or 0 for r in self._rows] + [0]) + 1)
        row.setdefault("created_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        self._rows.append(row)
        return row


def fdr_table(register: Register, q: float = Q) -> list[dict]:
    """Kayıttaki bütün denemeler için güncel FDR sonucu (kayıt sırasıyla).

    `verdict` deneme anındaki hüküm, `verdict_now` bugünkü aileyle: sonraki denemeler bir zincirin düzeltilmiş değerini
    eşiğin üstüne ittiyse "destekleniyor" artık "desteklenmiyor" okunur.
    """
    rows = register.all()
    pvalues = [row.get("p_discovery") if row.get("p_discovery") is not None else float("nan") for row in rows]
    passed, adjusted = benjamini_hochberg(pvalues, q)
    table = []
    for i, row in enumerate(rows):
        original = row.get("verdict")
        now = original
        if original == "destekleniyor" and not passed[i]:
            now = "desteklenmiyor"  # sonraki denemeler düzeltilmiş değeri eşiğin üstüne itti
        table.append({"id": row.get("id"), "source": row.get("source"), "label": row.get("label"),
                      "p_discovery": row.get("p_discovery"), "q_value": adjusted[i], "passed": passed[i],
                      "verdict": original, "verdict_now": now, "suspicious": row.get("suspicious")})
    return table


def _direct_p(result: dict) -> float:
    value = result["direct"]["p_value"]
    return float("nan") if value is None else float(value)


def verdict(discovery: dict, confirmation: dict, fdr_passed: bool, alpha: float = ALPHA) -> tuple[str, str]:
    """(hüküm, kısa neden). Zincir ancak yazıldığı yönde (fark > 0) olursa desteklenir; ters giden zincir "ters"."""
    if discovery["yetersiz"]:
        return "belirsiz", "bulma döneminde örnek yetersiz (n < 30)"
    if not fdr_passed:
        return "desteklenmiyor", "bulma döneminde çoklu deneme düzeltmesinden geçemedi"
    if discovery["direct"]["lift"] <= 0:
        return "ters", "bulma döneminde yol, yazıldığı yönün tersine daha az gerçekleşiyor (fark ≤ 0)"
    if confirmation["yetersiz"] or confirmation["direct"]["n"] == 0:
        return "belirsiz", "doğrulama döneminde örnek yetersiz"
    p_conf = _direct_p(confirmation)
    if confirmation["direct"]["lift"] > 0 and not math.isnan(p_conf) and p_conf < alpha:
        reason = "bulma ve doğrulama dönemlerinde aynı yönde ve şans sınırının dışında"
        if discovery["suspicious"] or confirmation["suspicious"]:
            reason += "; ama okumalar tutarsız (ara adım gerçek aracı olmayabilir)"
        return "destekleniyor", reason
    return "desteklenmiyor", "doğrulama döneminde tutmadı (fark ≤ 0 ya da p ≥ %s)" % alpha


def evaluate(panel: pd.DataFrame, spec: dict, register: Register, *, source: str = "hipotez", q: float = Q,
             label: str | None = None) -> dict:
    """Zinciri bulma ve doğrulama döneminde ölçer, denemeyi kaydeder, FDR'yi kayıttaki herkesle birlikte uygular."""
    discovery = chain.run_chain(panel, spec, period=DISCOVERY)
    confirmation = chain.run_chain(panel, spec, period=CONFIRMATION)
    p_discovery = _direct_p(discovery)
    pvalues = [row.get("p_discovery") if row.get("p_discovery") is not None else float("nan")
               for row in register.all()] + [p_discovery]
    passed, adjusted = benjamini_hochberg(pvalues, q)
    fdr = {"passed": passed[-1], "q_value": adjusted[-1], "q": q, "family": len(pvalues)}
    decision, reason = verdict(discovery, confirmation, fdr["passed"])
    record = register.add({"spec": spec, "source": source, "label": label, "p_discovery": p_discovery,
                           "p_confirmation": _direct_p(confirmation), "verdict": decision, "reason": reason,
                           "n_discovery": discovery["direct"]["n"], "n_confirmation": confirmation["direct"]["n"],
                           "suspicious": bool(discovery["suspicious"] or confirmation["suspicious"])})
    return _clean({
        "id": record["id"], "spec": spec, "source": source, "label": label,
        "discovery": discovery, "confirmation": confirmation, "fdr": fdr, "trials": len(pvalues),
        "verdict": decision, "reason": reason,
        "note": NOTE.format(n=len(pvalues)),
    })
