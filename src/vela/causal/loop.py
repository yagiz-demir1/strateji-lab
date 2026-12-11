"""Nedensellik otomatik araştırma döngüsü (G-155, Yağız 10.12, yapay zeka 3. paket).

Her tur bir `propose.propose` çağrısıdır: model önceki Gemini önerilerinin **sadece bulma dönemi** sonucunu (p, n)
görür, yeni zincirler önerir; motor ölçer, her öneri deneme kaydına ve ileri test kaydına girer (FDR ailesi büyür:
ne kadar çok tur, o kadar sıkı eşik). Doğrulama sonucu ve hüküm modele hiç gösterilmez.

Günlük tur sınırı (`Budget`, `VELA_DONGU_LIMIT`, varsayılan 10) kotayı ve deneme şişmesini sınırlar; sayaç
`veri/nedensellik/dongu.json`'dadır, gün UTC'ye göre değişir. Sınır doluyken model hiç çağrılmaz. Arayüz turları
tek tek ister; "Durdur" sonraki turu başlatmaz.
"""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from vela.causal import forward, propose, trials

FILE = "dongu.json"
DEFAULT_LIMIT = 10
_LOCK = threading.Lock()


class LimitReached(RuntimeError):
    """Bugünkü tur sınırı doldu."""


def _today(now: pd.Timestamp | None) -> str:
    stamp = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    return stamp.tz_convert("UTC").strftime("%Y-%m-%d")


class Budget:
    """Günlük tur sayacı: {"gün": sayı} dosyası."""

    def __init__(self, path: Path, limit: int | None = None):
        self.path = Path(path)
        if limit is None:
            try:
                limit = int(os.environ.get("VELA_DONGU_LIMIT", "") or DEFAULT_LIMIT)
            except ValueError:
                limit = DEFAULT_LIMIT
        self.limit = max(0, int(limit))

    def _read(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def used(self, now: pd.Timestamp | None = None) -> int:
        return int(self._read().get(_today(now), 0))

    def left(self, now: pd.Timestamp | None = None) -> int:
        return max(0, self.limit - self.used(now))

    def state(self, now: pd.Timestamp | None = None) -> dict:
        return {"used": self.used(now), "limit": self.limit, "left": self.left(now)}

    def take(self, now: pd.Timestamp | None = None) -> int:
        """Bir tur ayırır (dosyaya yazar); sınır doluysa LimitReached. Döner: bugünkü tur numarası."""
        with _LOCK:
            data = self._read()
            day = _today(now)
            used = int(data.get(day, 0))
            if used >= self.limit:
                raise LimitReached(f"Bugünkü otomatik araştırma sınırı doldu ({self.limit} tur). Yarın devam "
                                   "edebilir; sınır VELA_DONGU_LIMIT ile değişir.")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({day: used + 1}), encoding="utf-8")  # eski günler tutulmaz
            return used + 1

    def give_back(self, now: pd.Timestamp | None = None) -> None:
        """Başarısız turu geri verir (model hata verdi, hiçbir şey ölçülmedi)."""
        with _LOCK:
            data = self._read()
            day = _today(now)
            if int(data.get(day, 0)) > 0:
                self.path.write_text(json.dumps({day: int(data[day]) - 1}), encoding="utf-8")


def run_round(panel: pd.DataFrame, request: str, ask: Callable[[str], str], register: trials.Register,
              forward_log: forward.ForwardLog, budget: Budget, *, count: int = 2,
              symbols: pd.DataFrame | None = None, allow_stocks: bool = False,
              now: pd.Timestamp | None = None, reject_log: propose.RejectLog | None = None) -> dict:
    """Bir tur: sınırı kontrol eder, modelden öneri ister, ölçer. Döner: öneri sonucu + "round" + "budget"."""
    number = budget.take(now)
    try:
        result = propose.propose(panel, request, ask, register, forward_log, count=count, symbols=symbols,
                                 allow_stocks=allow_stocks, now=now, reject_log=reject_log)
    except Exception:  # model çağrısı düştü (kota, ağ): tur sayılmaz
        budget.give_back(now)
        raise
    result.update({"round": number, "budget": budget.state(now)})
    return result
