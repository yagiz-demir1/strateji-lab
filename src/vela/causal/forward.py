"""Nedensellik zincirlerinin ileri test kaydı (G-144, nedensellik 5. parça).

Neden: yapay zekanın önerdiği zincirde geçmiş veri "temiz" değildir; model o dönemi eğitiminden biliyor olabilir. Bu
yüzden zincir kaydedildiği andan **sonraki** olaylarla ayrıca ölçülür. Kağıt işlem kaydının (`forward/paper.py`)
zincirler için karşılığıdır.

- Kayıt (`veri/nedensellik/ileri.jsonl`): tarif, kaynak, mekanizma, deneme numarası ve başlangıç günü. Sadece eklenir.
- Başlangıç: kaydın yapıldığı günden (UTC) sonraki ilk iş günü. O günün kapanışı kayıt anında belli olmayabilirdi.
- Ölçüm (`check`): `chain.run_chain(period=(başlangıç, None))`; sadece başlangıçtan sonraki **olaylar** sayılır (eşik
  penceresi geçmişten okunur, bu geleceğe bakmak değildir). Durum:
  - `bekliyor`: örnek yetersiz (n < 30) ya da şans testi yapılamıyor,
  - `tutuyor`: yol yazıldığı yönde taban orandan sık ve p < 0,05,
  - `tutmuyor`: diğer durumlar.
"""

from __future__ import annotations

import math
import os
from pathlib import Path

import pandas as pd

from vela.causal import chain, sectors, trials

FILE = "ileri.jsonl"
ALPHA = 0.05


def start_after(now: pd.Timestamp | None = None) -> str:
    """Kayıt anından (UTC) sonraki ilk iş günü, "YYYY-AA-GG". Saat dilimi olmayan zaman UTC sayılır."""
    now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    if now.tzinfo is not None:
        now = now.tz_convert("UTC").tz_localize(None)
    return (now.normalize() + pd.offsets.BDay(1)).strftime("%Y-%m-%d")


class ForwardLog(trials.Register):
    """İleri test kaydı: deneme kaydıyla aynı dosya biçimi (JSON satırları, sadece eklenir)."""

    def __init__(self, path: str | os.PathLike | None = None):
        super().__init__(Path(path) if path else
                         Path(os.environ.get("VELA_NEDENSELLIK_DIR") or trials.DEFAULT_DIR) / FILE)

    def add_chain(self, spec: dict, *, source: str, label: str | None, trial_id: int | None, start: str) -> dict:
        return self.add({"spec": spec, "source": source, "label": label, "trial_id": trial_id,
                         "start": pd.Timestamp(start).strftime("%Y-%m-%d")})


def check(panel: pd.DataFrame, entry: dict, alpha: float = ALPHA) -> dict:
    """Kayıttaki zincirin başlangıçtan sonraki olaylarla ölçümü."""
    result = chain.run_chain(panel, entry["spec"], period=(entry["start"], None))
    direct = result["direct"]
    p = direct.get("p_value")
    p = float("nan") if p is None else float(p)
    if direct["n"] < 30 or result["yetersiz"] or math.isnan(p):
        status = "bekliyor"
    elif direct["lift"] > 0 and p < alpha:
        status = "tutuyor"
    else:
        status = "tutmuyor"
    return trials._clean({"id": entry.get("id"), "trial_id": entry.get("trial_id"), "source": entry.get("source"),
                          "label": entry.get("label"), "start": entry["start"], "status": status, "n": direct["n"],
                          "p_chain": direct["p_chain"], "base_rate": direct.get("base_rate"), "lift": direct["lift"],
                          "p_value": p, "survivors": direct["survivors"], "suspicious": result["suspicious"]})


def check_all(panel: pd.DataFrame, log: ForwardLog, symbols: pd.DataFrame | None = None) -> list[dict]:
    """Bütün kayıtlar. `symbols` verilirse ve tabloda sektör serisi yoksa eklenir. Ölçülemeyen kayıt "hata" olur."""
    if symbols is not None and not sectors.sector_columns(panel):
        panel = sectors.add_sector_series(panel, symbols)
    rows = []
    for entry in log.all():
        try:
            rows.append(check(panel, entry))
        except (KeyError, ValueError) as error:
            rows.append({"id": entry.get("id"), "trial_id": entry.get("trial_id"), "source": entry.get("source"),
                         "label": entry.get("label"), "start": entry.get("start"), "status": "hata",
                         "error": str(error)})
    return rows
