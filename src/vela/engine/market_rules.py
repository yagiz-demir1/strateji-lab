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


# --- Tavan/taban (fiyat marjı) kuralı (G-169, Yağız 11.12) ---------------------------------------------------------
# BIST hisselerinde günlük fiyat değişimi ±%10 ile sınırlıdır. Kapanış tavandaysa o kapanıştan alım emri çoğu zaman
# dolmaz (satıcı yok), tabandaysa satış dolmaz. Motor bunu bilmezse momentum stratejileri iyi görünür. Gerçek veride
# (BIST 100, 2000–2026) ölçüm: 20 günlük kırılım stratejisinde yıllık getiri ortalama −0,7 puan, sert yükselişi
# izleyen stratejide −1,9 puan değişti (en kötü sembolde −25); 50/200 ortalama kesişiminde etkisi yok.
# Veri düzeltilmiş fiyat olduğu için sınır tam %10 değil: %9,5 ve üstü değişim ve kapanışın günün en yükseğinde (tavan)
# ya da en düşüğünde (taban) olması "kilitli" sayılır. "next_open"da işlem ertesi günün açılışında olduğu için o
# açılışın tavanda (açılış = en yüksek) ya da tabanda (açılış = en düşük) olmasına bakılır.

PRICE_LIMIT_MARKETS = {("BIST", "hisse")}
LIMIT_MOVE = 0.095


def has_price_limits(symbol: str) -> bool:
    """Bu piyasada günlük tavan/taban sınırı var mı (BIST hissesi)?"""
    market = _market(symbol)
    if market is None:  # katalogda yok: BIST hissesi soneki (endeksler XU… ile başlar)
        return symbol.upper().endswith(".IS") and not symbol.upper().startswith("XU")
    return market[:2] in PRICE_LIMIT_MARKETS


def locked_days(prices: pd.DataFrame, execution: str = "close") -> tuple[pd.Series, pd.Series]:
    """Her sinyal günü için (alım kilitli, satım kilitli) bool serileri.

    "close": sinyal günü kapanışı tavanda/tabanda mı. "next_open": ertesi günün açılışı tavanda/tabanda mı.
    "next_close": ertesi günün kapanışı (portföy hesabı "ertesi gün açılışı"nda pozisyonu bir gün geciktirip
    kapanıştan doldurur, `portfolio_measure.lag_for_execution`). Son gün için ertesi gün yok: kilitli değil.
    Önceki kapanışı olmayan ilk gün ve açılışı eksik (0 ya da boş) gün kilitli sayılmaz.
    """
    if execution not in ("close", "next_open", "next_close"):
        raise ValueError(f"Bilinmeyen execution yöntemi: {execution}")
    close = prices["close"].astype(float)
    prev_close = close.shift(1)
    price = prices["open"].astype(float) if execution == "next_open" else close
    top, bottom = prices["high"].astype(float), prices["low"].astype(float)
    price = price.where(price > 0)  # eksik açılış ölçümde önceki kapanışla doldurulur: kilit sayılmaz
    move = price / prev_close - 1.0
    at_top = (price - top).abs() <= 1e-9 * price.abs().clip(lower=1.0)
    at_bottom = (price - bottom).abs() <= 1e-9 * price.abs().clip(lower=1.0)
    up = ((move >= LIMIT_MOVE) & at_top).fillna(False)
    down = ((move <= -LIMIT_MOVE) & at_bottom).fillna(False)
    if execution in ("next_open", "next_close"):
        up = up.shift(-1, fill_value=False)
        down = down.shift(-1, fill_value=False)
    return up.astype(bool), down.astype(bool)


def block_locked_trades(positions: pd.Series, buy_locked: pd.Series, sell_locked: pd.Series) -> tuple[pd.Series, int]:
    """Kilitli günde istenen alım (pozisyon artışı) ya da satım (azalış) yapılmaz; pozisyon önceki hâlinde kalır ve
    ertesi gün hedefe yeniden gidilir. Döner: gerçekleşen pozisyonlar ve engellenen işlem günü sayısı."""
    target = positions.to_numpy(dtype=float)
    up = buy_locked.reindex(positions.index, fill_value=False).to_numpy(dtype=bool)
    down = sell_locked.reindex(positions.index, fill_value=False).to_numpy(dtype=bool)
    out = target.copy()
    current, blocked = 0.0, 0
    for i, wanted in enumerate(target):
        if (wanted > current and up[i]) or (wanted < current and down[i]):
            blocked += 1
        else:
            current = wanted
        out[i] = current
    return pd.Series(out, index=positions.index, name=positions.name), blocked


def restrict_price_limits(positions: pd.Series, prices: pd.DataFrame, symbol: str,
                          execution: str = "close") -> tuple[pd.Series, str | None]:
    """Tavan/taban sınırı olan piyasada kilitli günlerdeki işlemleri erteler; etkilenen gün varsa not döner.

    `prices` sembolün yerel fiyatlarıdır (tarihleri pozisyonları kapsar; önceki gün de varsa ilk gün de ölçülür).
    """
    if not has_price_limits(symbol) or positions.empty:
        return positions, None
    up, down = locked_days(prices, execution)
    limited, blocked = block_locked_trades(positions, up, down)
    if blocked == 0:
        return positions, None
    note = (f"{symbol}: tavan/taban kuralı: kapanışı tavanda olan günde alım, tabanda olan günde satım yapılamadı "
            f"({blocked} gün); işlem ertesi güne kaldı.") if execution != "next_open" else (
        f"{symbol}: tavan/taban kuralı: açılışı tavanda olan günde alım, tabanda olan günde satım yapılamadı "
        f"({blocked} gün); işlem ertesi güne kaldı.")
    return limited, note
