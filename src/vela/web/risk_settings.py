"""Risk ayarları (strateji testi ve toplu test): istekteki `risk` alanı ve motorun risk kurallarına bağlantı.

Hesap `vela.engine.risk` içinde; burada istek modeli, pozisyonlara uygulama ve ekranda gösterilecek özet var.
Varsayılan (hepsi boş) eski davranıştır: stratejinin pozisyonları aynen kullanılır.
"""

from typing import Callable

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, model_validator

from vela.engine.risk import RiskRules, apply_trade_rules, halt_on_drawdown, stop_distance


class RiskSettings(BaseModel):
    """İstekle gelen risk kuralları; verilmeyen alan kapalıdır."""
    model_config = ConfigDict(extra="forbid")

    risk_pct: float | None = Field(default=None, gt=0, le=100)  # işlem başına riske edilen sermaye %
    stop_pct: float | None = Field(default=None, gt=0, le=99)  # zarar kes: girişten yüzde mesafe
    stop_atr: float | None = Field(default=None, gt=0, le=50)  # zarar kes: ATR (14) katı
    max_drawdown_pct: float | None = Field(default=None, gt=0, le=99)  # bu düşüşte işlem durur

    @model_validator(mode="after")
    def _check(self):
        self.rules()  # tutarsız seçim (ör. zarar kessiz risk) 422 olarak döner
        return self

    def rules(self) -> RiskRules:
        return RiskRules(risk_pct=self.risk_pct, stop_pct=self.stop_pct, stop_atr=self.stop_atr,
                         max_drawdown_pct=self.max_drawdown_pct)

    @property
    def active(self) -> bool:
        return self.rules().active


def sized_positions(frame: pd.DataFrame, positions: pd.Series, settings: RiskSettings) -> tuple[pd.Series, dict]:
    """Zarar kes ve boyutu uygular. `frame`: stratejinin gördüğü yerel mumlar (ATR ısınması için daha uzun olabilir)."""
    rules = settings.rules()
    distance = stop_distance(frame, rules)
    if distance is None:
        return positions, {"trades": None, "stops": 0, "avg_size": None}
    close = frame["close"].astype(float).reindex(positions.index)
    return apply_trade_rules(close, positions, distance.reindex(positions.index), rules.risk_pct)


def limit_drawdown(positions, run: Callable, settings: RiskSettings):
    """Azami düşüş sınırı: `run(pozisyonlar) → sermaye`. Döner: (pozisyonlar, sermaye, durma günü ya da None)."""
    equity = run(positions)
    limited, day = halt_on_drawdown(positions, equity, settings.max_drawdown_pct)
    if day is None:
        return positions, equity, None
    return limited, run(limited), day


def risk_summary(settings: RiskSettings, info: dict | None, halted: pd.Timestamp | None,
                 without: dict | None = None) -> dict | None:
    """Yanıttaki `risk` alanı; kural yoksa None. `without`: kurallar olmadan aynı testin metrikleri."""
    if not settings.active:
        return None
    info = info or {}
    return {
        "settings": settings.model_dump(),
        "trades": info.get("trades"),
        "stops": info.get("stops", 0),
        "avg_size": info.get("avg_size"),
        "halted": halted.date().isoformat() if halted is not None else None,
        "without": without,
    }


def risk_notes(settings: RiskSettings, info: dict | None, halted: pd.Timestamp | None) -> list[str]:
    """Sonucun altında görünen kısa açıklamalar."""
    notes = []
    if settings.stop_pct is not None or settings.stop_atr is not None:
        notes.append("Zarar kes günlük kapanışla kontrol edilir; boşluklu düşüşte kayıp seçilen mesafeden büyük olabilir.")
    if halted is not None:
        notes.append(f"Azami düşüş sınırı (%{settings.max_drawdown_pct:g}) {halted.date().isoformat()} tarihinde "
                     "aşıldı; o günden sonra işlem yapılmadı.")
    return notes


def stored_assumptions(assumptions: BaseModel, settings: RiskSettings) -> dict:
    """Geçmişe yazılan varsayımlar: risk kuralı varsa `risk` anahtarıyla (geçmişte hangi kuralla test edildiği)."""
    stored = assumptions.model_dump()
    if settings.active:
        stored["risk"] = settings.model_dump(exclude_none=True)
    return stored
