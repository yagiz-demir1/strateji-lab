"""Test varsayımları (G-111): geçmiş veride varsayılan alım satımın nasıl hesaplanacağı.

Gerçek emir gönderilmez; bunlar strateji testinin hesap seçenekleridir (çekirdek: G-056 … G-058).

- `execution`: "close" (sinyal günü kapanışında işlem; eski varsayılan) ya da "next_open" (sinyal kapanışta oluşur,
  işlem ertesi günün açılışında; daha gerçekçi).
- `borrow_bps`: açığa satışta ödünç maliyeti (yıllık, baz puan). Sadece açık pozisyon taşınan günlerde düşülür.
- `currency`: "local" (varlığın kendi para birimi), "USD", "TRY" ya da "EUR" (sonuç o para biriminde ölçülür;
  G-341, Yağız 11.12: TL ve EUR eklendi). Her gün o günün kuruyla çevrilir.
  Strateji kodu her zaman yerel fiyatı görür; para birimi sadece ölçümü değiştirir.
- `cash` (G-122): "none" (boştaki para getiri kazanmaz, Sharpe faiz düşülmeden ölçülür; eski davranış) ya da
  "rate" (boştaki para varlığın para biriminin faizini kazanır; Sharpe ölçüm para biriminin faizine göre ölçülür).
- `costs` (07.12): "fixed" (istekteki `cost_bps` her sembolde; eski davranış) ya da "market" (sembolün piyasasına göre
  komisyon + kayma [+ vergi], `vela.engine.market_rules`).
- `shorts` (07.12): "allow" (her yerde açığa satış; eski davranış) ya da "market" (BIST hisselerinde kısa pozisyon 0).
- `limits` (G-169, 11.12): "none" (tavan/taban yok sayılır; eski davranış) ya da "market" (BIST hisselerinde kapanışı
  tavanda olan günde alım, tabanda olan günde satım yapılamaz; işlem ertesi güne kalır, `market_rules`).
"""

from typing import Callable, Literal, NamedTuple

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

from vela.data.cash import cash_series
from vela.data.rates import currency_of
from vela.data.symbols import get_symbol
from vela.engine.market_rules import describe_cost, restrict_price_limits, restrict_shorts, trade_cost_bps

# 1 birim yerel paranın USD değeri: (kur sembolü, ters mi). USD/TRY ters çevrilir (1 TL = 1 / kur dolar).
FX_SYMBOLS = {"TRY": ("USDTRY=X", True), "EUR": ("EURUSD=X", False), "GBP": ("GBPUSD=X", False),
              "JPY": ("JPY=X", True)}  # JPY=X: USD/JPY


class Assumptions(BaseModel):
    """İstekle gelen test varsayımları; verilmeyen alan eski davranıştır."""
    model_config = ConfigDict(extra="forbid")

    execution: Literal["close", "next_open"] = "close"
    borrow_bps: float = Field(default=0.0, ge=0, le=5000)
    currency: Literal["local", "USD", "TRY", "EUR"] = "local"
    cash: Literal["none", "rate"] = "none"
    costs: Literal["fixed", "market"] = "fixed"
    shorts: Literal["allow", "market"] = "allow"
    limits: Literal["none", "market"] = "none"


class Measure(NamedTuple):
    """Ölçüm serileri: kapanış, `run_backtest` seçenekleri, Sharpe'ın ölçüleceği risksiz getiri (yoksa None), notlar."""
    close: pd.Series
    options: dict
    risk_free: pd.Series | None
    notes: list[str]


def describe_for_model(assumptions: Assumptions, cost_bps: float) -> str:
    """Araştırmada modele verilen istemde test koşulları (madde madde, Türkçe).

    Model adayları bu koşullara göre tasarlasın: ör. faizli hesapta sürekli piyasada kalan strateji faizi kaçırır.
    """
    lines = []
    if assumptions.execution == "next_open":
        lines.append("- İşlem zamanı: sinyal günün kapanışıyla hesaplanır, pozisyon bir gün sonra değişir "
                     "(aynı gün kapanışında işlem yapılamaz).")
    else:
        lines.append("- İşlem zamanı: sinyal günün kapanışında işlem yapılır.")
    if assumptions.cash == "rate":
        lines.append("- Boştaki para: piyasada olmayan para politika faizini kazanır (TRY'de yüksek) ve Sharpe faizin "
                     "üstündeki getiriye göre ölçülür. Sürekli piyasada kalan strateji bu faizi kaçırır.")
    else:
        lines.append("- Boştaki para: getiri kazanmaz; Sharpe faiz düşülmeden ölçülür.")
    if assumptions.currency != "local":
        lines.append(f"- Para birimi: sonuçlar {assumptions.currency}'ye çevrilerek ölçülür (her gün o günün kuruyla); "
                     "sinyaller yerel fiyattan hesaplanır.")
    else:
        lines.append("- Para birimi: sonuçlar her sembolün kendi para biriminde ölçülür.")
    if assumptions.costs == "market":
        lines.append("- İşlem maliyeti: sembolün piyasasına göre komisyon ve kayma (ör. BIST hissesi 20, ABD hissesi 5 "
                     "baz puan) her alım ve satımda.")
    else:
        lines.append(f"- İşlem maliyeti: her alım ve satımda işlem tutarının {cost_bps:g} baz puanı.")
    if assumptions.shorts == "market":
        lines.append("- Açığa satış: BIST hisselerinde yapılamaz (kısa pozisyon nakitte bekler).")
    if assumptions.limits == "market":
        lines.append("- Tavan/taban: BIST hisselerinde fiyat günün sınırında (±%10) kilitliyse o gün alım (tavanda) ya da "
                     "satım (tabanda) yapılamaz; işlem ertesi güne kalır.")
    if assumptions.borrow_bps:
        lines.append("- Açığa satışın ödünç maliyeti portföy hesabına girmez.")
    lines.append("- Sonuç ayrıca enflasyondan arındırılarak (reel getiri) raporlanır; karar Sharpe ve deflated "
                 "Sharpe'a göre verilir.")
    return "\n".join(lines)


def effective_cost(symbol: str, cost_bps: float, assumptions: Assumptions) -> float:
    """Sembolde kullanılan işlem maliyeti: "market"te piyasanın profili, yoksa istekteki sabit değer."""
    return trade_cost_bps(symbol) if assumptions.costs == "market" else float(cost_bps)


def portfolio_cost(symbols, cost_bps: float, assumptions: Assumptions) -> float | dict[str, float]:
    """Portföy hesabının maliyeti: "market"te sembol başına sözlük, yoksa tek sayı (eski hesap)."""
    if assumptions.costs != "market":
        return float(cost_bps)
    return {symbol: trade_cost_bps(symbol) for symbol in symbols}


def cost_note(symbols, assumptions: Assumptions) -> str | None:
    """Piyasaya göre maliyetin açıklaması (notlar): tek sembolde ayrıntılı, çok sembolde aralık."""
    if assumptions.costs != "market":
        return None
    symbols = list(symbols)
    if len(symbols) == 1:
        return f"İşlem maliyeti piyasaya göre: {describe_cost(symbols[0])}."
    costs = sorted({trade_cost_bps(symbol) for symbol in symbols})
    span = f"{costs[0]:g}" if len(costs) == 1 else f"{costs[0]:g}–{costs[-1]:g}"
    return f"İşlem maliyeti piyasaya göre (komisyon + kayma): sembol başına {span} bps."


def allowed_positions(positions: pd.Series, symbol: str, assumptions: Assumptions) -> tuple[pd.Series, str | None]:
    """"market"te açığa satışın kapalı olduğu piyasada kısa pozisyonlar 0'a çekilir (not döner)."""
    if assumptions.shorts != "market":
        return positions, None
    return restrict_shorts(positions, symbol)


def limited_positions(positions: pd.Series, prices: pd.DataFrame, symbol: str, assumptions: Assumptions, *,
                      portfolio: bool = False) -> tuple[pd.Series, str | None]:
    """"market"te tavan/taban kilitli günlerdeki alım ya da satım ertesi güne kalır (not döner; G-169).

    `prices`: sembolün yerel fiyatları (USD'ye çevrilmeden; sınır yerel fiyatın günlük değişimine göredir).
    `portfolio`: portföy hesabı "ertesi gün açılışı"nda pozisyonu bir gün geciktirip kapanıştan doldurur; kilit de
    ertesi günün kapanışına bakar.
    """
    if assumptions.limits != "market":
        return positions, None
    execution = assumptions.execution
    if portfolio and execution == "next_open":
        execution = "next_close"
    return restrict_price_limits(positions, prices, symbol, execution)


def symbol_currency(symbol: str) -> str:
    try:
        return str(get_symbol(symbol)["currency"])
    except KeyError:
        return currency_of(symbol)


def usd_per_unit(symbol: str, index: pd.DatetimeIndex, read_daily: Callable[[str], pd.DataFrame]) -> pd.Series | None:
    """Verilen günlerde sembolün 1 birim parasının USD değeri; para birimi zaten USD ise None.

    Kur, o güne kadarki son kapanışla hizalanır (ileri doldurma: geleceğe bakmaz). Kur verisi yoksa ya da ilk
    günleri kapsamıyorsa ValueError.
    """
    return currency_usd_value(symbol_currency(symbol), index, read_daily, symbol)


def measure_per_unit(symbol: str, index: pd.DatetimeIndex, target: str,
                     read_daily: Callable[[str], pd.DataFrame]) -> pd.Series | None:
    """G-341: sembolün 1 birim parasının `target` karşılığı (her gün o günün kuru, USD üzerinden); aynıysa None."""
    if target == symbol_currency(symbol):
        return None
    local = usd_per_unit(symbol, index, read_daily)
    target_usd = currency_usd_value(target, index, read_daily, symbol)
    if target_usd is None:
        return local
    return (1.0 if local is None else local) / target_usd


def currency_usd_value(currency: str, index: pd.DatetimeIndex, read_daily: Callable[[str], pd.DataFrame],
                       symbol: str) -> pd.Series | None:
    """1 birim `currency`nin USD değeri (o güne kadarki son kur); USD ise None. Kur yoksa ValueError."""
    if currency == "USD":
        return None
    if currency not in FX_SYMBOLS:
        raise ValueError(f"{symbol}: {currency} için USD kuru tanımlı değil.")
    fx_symbol, inverse = FX_SYMBOLS[currency]
    try:
        fx = read_daily(fx_symbol)
    except Exception:
        fx = pd.DataFrame()
    if fx.empty:
        raise ValueError(f"{symbol}: {currency} çevrimi için kur verisi ({fx_symbol}) yüklenemedi.")
    rate = fx["close"].astype(float)
    rate = 1.0 / rate if inverse else rate
    aligned = rate.reindex(rate.index.union(index)).ffill().reindex(index)
    if aligned.isna().any():
        first = rate.index[0].date().isoformat()
        raise ValueError(f"{symbol}: kur verisi ({fx_symbol}) {first} tarihinde başlıyor; daha eski günler çevrilemez.")
    return aligned


def usd_window(prices: pd.DataFrame, symbol: str, assumptions: Assumptions,
               read_daily: Callable[[str], pd.DataFrame]) -> tuple[pd.DataFrame, str | None]:
    """Çevrilen ölçümde fiyatları gereken kurların ilk gününden başlatır (gerçek veri 06.12: BIST 2000, USDTRY 2005).

    Adı eski (ilk hâli sadece USD içindi; G-341'den beri TRY ve EUR ölçümü de). Dönem kısaldıysa (fiyatlar, not) döner;
    kısalmadıysa not None. Sembol çevrimde kullanılan kurun kendisiyse (ör. USD ölçümünde USDTRY=X) ValueError:
    çevrilince sabit 1 olur. Kur hiç yoksa fiyatlar aynen döner (hatayı `measured` verir).
    """
    target = measure_currency(symbol, assumptions)
    local = symbol_currency(symbol)
    if target == local or prices.empty:
        return prices, None
    needed = [FX_SYMBOLS[c][0] for c in (local, target) if c != "USD" and c in FX_SYMBOLS]
    if symbol in needed:
        raise ValueError(f"{symbol} kurunun kendisi; {target} bazında ölçülünce sabit 1 olur (anlamsız). "
                         "Para birimi olarak 'yerel'i seçin.")
    starts = []
    for fx_symbol in needed:
        try:
            fx = read_daily(fx_symbol)
        except Exception:
            return prices, None
        if fx.empty:
            return prices, None
        starts.append((fx.index[0], fx_symbol))
    if not starts:
        return prices, None
    first, fx_symbol = max(starts)
    if prices.index[0] >= first:
        return prices, None
    trimmed = prices[prices.index >= first]
    if trimmed.empty:
        raise ValueError(f"{symbol}: kur verisi ({fx_symbol}) {first.date().isoformat()} tarihinde başlıyor; "
                         f"bu tarihten sonra fiyat yok, {target}'ye çevrilemez.")
    trimmed.attrs = {**prices.attrs, "kur_sembolu": fx_symbol}  # dönemi kısaltan kur (toplu test notu)
    note = (f"{target} ölçümü {first.date().isoformat()} tarihinde başladı: kur verisi ({fx_symbol}) o gün başlıyor, "
            f"önceki {len(prices) - len(trimmed)} gün çevrilemez.")
    return trimmed, note


def measure_currency(symbol: str, assumptions: Assumptions) -> str:
    """Sonucun ölçüldüğü para birimi: seçilen para (USD, TRY, EUR) ya da "local"de varlığın parası."""
    return symbol_currency(symbol) if assumptions.currency == "local" else assumptions.currency


def measured(prices: pd.DataFrame, symbol: str, assumptions: Assumptions,
             read_daily: Callable[[str], pd.DataFrame]) -> Measure:
    """Ölçüm serileri (`Measure`): kapanış, `run_backtest` seçenekleri, risksiz getiri, notlar.

    `prices` yerel para birimindedir (strateji bunu görür). Dönen kapanış ve açılış ölçüm para birimindedir.
    `cash="rate"` ise seçeneklere `cash_returns` (boştaki nakdin günlük getirisi) eklenir ve `risk_free` dolar.
    """
    notes: list[str] = []
    close, open_prices = prices["close"], prices["open"]
    bad_close = ~(close > 0)
    if bad_close.any():  # ör. CL=F 20.04.2020 (-37,63 $): günlük getiri tanımsız, sonuçlar anlamsız olurdu
        first = close.index[bad_close.to_numpy()][0]
        raise ValueError(f"{int(bad_close.sum())} günde kapanış fiyatı sıfır ya da negatif "
                         f"(ilki {first.date().isoformat()}); getiri hesaplanamaz. Daha sonraki bir dönemi deneyin.")
    if assumptions.execution == "next_open":
        # Gerçek veride açılış ara sıra boş ya da 0 gelir (özellikle eski BIST verisi): önceki kapanış kullanılır.
        bad_open = ~(open_prices > 0)
        if bad_open.any():
            open_prices = open_prices.where(~bad_open).fillna(close.shift(1)).fillna(close)
            notes.append(f"{int(bad_open.sum())} günde açılış fiyatı yoktu; önceki kapanış kullanıldı.")
    rate = None
    target = measure_currency(symbol, assumptions)
    if assumptions.currency != "local":
        rate = measure_per_unit(symbol, prices.index, target, read_daily)
        if rate is None:
            notes.append(f"Varlık zaten {target} ile fiyatlanıyor; çevrim yapılmadı.")
        else:
            close, open_prices = close * rate, open_prices * rate
            notes.append(f"Sonuçlar {target} bazında ({symbol_currency(symbol)} → {target}); sinyaller yerel fiyattan "
                         "hesaplandı.")
    options = {"execution": assumptions.execution, "borrow_bps": assumptions.borrow_bps}
    if assumptions.execution == "next_open":
        options["open_prices"] = open_prices
    risk_free = None
    if assumptions.cash == "rate":
        cash = cash_series(prices.index, symbol_currency(symbol), target, usd_per_unit=rate)
        options["cash_returns"], risk_free = cash["idle"], cash["risk_free"]
        notes += cash["notes"]
    return Measure(close, options, risk_free, notes)
