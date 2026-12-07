"""Piyasaya göre gerçekçi test koşulları (güvenilirlik denetimi, 07.12): işlem maliyeti profili ve açığa satış kısıtı.

Maliyet, işlem tutarının baz puanı olarak her alım ve satımda düşülür (`run_backtest` `cost_bps`):
- komisyon: aracı kurum ve borsa ücretleri (BIST'te BSMV dahil);
- kayma: alış-satış makası ve emrin fiyatı oynatması (kapanış ya da açılış fiyatından tam işlem olmaz);
- vergi: Londra'da alışta %0,5 damga vergisi; motor alım ve satıma aynı oranı uyguladığı için işlem başına 25.
Değerler bireysel yatırımcı için ortalamadır, kesin değildir; "sabit maliyet" seçilince kullanıcının değeri geçer.

Açığa satış: BIST hisselerinde bireysel yatırımcı için fiilen kapalı sayılır (kredili hesap ve ödünç gerekir; SPK
2020, 2023 ve 2025'te uzun süreli yasaklar koydu). Bu piyasada kısa pozisyonlar 0'a çekilir. Endeksler (vadeli),
emtia ve dövizde kısa pozisyon mümkündür.
"""

from __future__ import annotations

import pandas as pd

from vela.data.symbols import get_symbol

FALLBACK_BPS = 10.0  # katalogda olmayan sembol: eski varsayılan

# (borsa, varlık sınıfı) → profil. Sınıfa göre genel profil "*" borsasıyla.
PROFILES: dict[tuple[str, str], dict] = {
    ("BIST", "hisse"): {"commission": 10.0, "slippage": 10.0, "label": "BIST hissesi"},
    ("NASDAQ", "hisse"): {"commission": 1.0, "slippage": 4.0, "label": "ABD hissesi"},
    ("NYSE", "hisse"): {"commission": 1.0, "slippage": 4.0, "label": "ABD hissesi"},
    ("XETRA", "hisse"): {"commission": 5.0, "slippage": 5.0, "label": "Almanya hissesi"},
    ("TSE", "hisse"): {"commission": 5.0, "slippage": 5.0, "label": "Japonya hissesi"},
    ("LSE", "hisse"): {"commission": 5.0, "slippage": 5.0, "tax": 25.0, "label": "Londra hissesi (damga vergisi)"},
    ("BIST", "endeks"): {"commission": 5.0, "slippage": 5.0, "label": "BIST endeksi (fon ya da vadeli)"},
    ("*", "endeks"): {"commission": 2.0, "slippage": 3.0, "label": "endeks (fon ya da vadeli)"},
    ("*", "emtia"): {"commission": 2.0, "slippage": 3.0, "label": "vadeli emtia"},
    ("*", "tahvil"): {"commission": 2.0, "slippage": 3.0, "label": "tahvil"},
    ("*", "doviz"): {"commission": 1.0, "slippage": 2.0, "label": "döviz"},
}
TRY_FX = {"commission": 5.0, "slippage": 10.0, "label": "TL'li döviz (geniş makas)"}
UNKNOWN = {"commission": FALLBACK_BPS, "slippage": 0.0, "label": "bilinmeyen piyasa"}

NO_SHORT_MARKETS = {("BIST", "hisse")}


def _market(symbol: str) -> tuple[str, str, str] | None:
    try:
        row = get_symbol(symbol)
    except KeyError:
        return None
    return str(row["exchange"]), str(row["asset_class"]), str(row["currency"])


def cost_profile(symbol: str) -> dict:
    """Sembolün piyasasının maliyet profili: commission, slippage, (varsa) tax baz puanı ve Türkçe etiket."""
    market = _market(symbol)
    if market is None:
        return dict(UNKNOWN)
    exchange, asset_class, currency = market
    if asset_class == "doviz" and currency == "TRY":
        return dict(TRY_FX)
    profile = PROFILES.get((exchange, asset_class)) or PROFILES.get(("*", asset_class)) or UNKNOWN
    return dict(profile)


def trade_cost_bps(symbol: str) -> float:
    """İşlem başına toplam maliyet (baz puan)."""
    profile = cost_profile(symbol)
    return float(profile["commission"] + profile["slippage"] + profile.get("tax", 0.0))


def describe_cost(symbol: str) -> str:
    """Notlarda görünen açıklama: "BIST hissesi 20 bps (komisyon 10 + kayma 10)"."""
    profile = cost_profile(symbol)
    parts = f"komisyon {profile['commission']:g} + kayma {profile['slippage']:g}"
    if profile.get("tax"):
        parts += f" + vergi {profile['tax']:g}"
    return f"{profile['label']} {trade_cost_bps(symbol):g} bps ({parts})"


def allow_shorts(symbol: str) -> bool:
    """Bu piyasada bireysel yatırımcı açığa satış yapabilir mi?"""
    market = _market(symbol)
    return market is None or market[:2] not in NO_SHORT_MARKETS


def restrict_shorts(positions: pd.Series, symbol: str) -> tuple[pd.Series, str | None]:
    """Açığa satışın kapalı olduğu piyasada kısa pozisyonları 0'a çeker; etkilenen gün varsa not döner."""
    if allow_shorts(symbol):
        return positions, None
    short_days = int((positions < 0).sum())
    if short_days == 0:
        return positions, None
    note = (f"{symbol}: BIST hisselerinde açığa satış bireysel yatırımcıya kapalı sayıldı; {short_days} gündeki "
            "kısa pozisyon nakitte beklendi.")
    return positions.clip(lower=0.0), note
