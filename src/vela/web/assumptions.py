"""Test varsayımları (G-111): geçmiş veride varsayılan alım satımın nasıl hesaplanacağı.

Gerçek emir gönderilmez; bunlar strateji testinin hesap seçenekleridir (çekirdek: G-056 … G-058).

- `execution`: "close" (sinyal günü kapanışında işlem; eski varsayılan) ya da "next_open" (sinyal kapanışta oluşur,
  işlem ertesi günün açılışında; daha gerçekçi).
- `borrow_bps`: açığa satışta ödünç maliyeti (yıllık, baz puan). Sadece açık pozisyon taşınan günlerde düşülür.
- `currency`: "local" (varlığın kendi para birimi) ya da "USD" (sonuç dolar bazında ölçülür).
  Strateji kodu her zaman yerel fiyatı görür; para birimi sadece ölçümü değiştirir.
- `cash` (G-122): "none" (boştaki para getiri kazanmaz, Sharpe faiz düşülmeden ölçülür; eski davranış) ya da
  "rate" (boştaki para varlığın para biriminin faizini kazanır; Sharpe ölçüm para biriminin faizine göre ölçülür).
- `costs` (07.12): "fixed" (istekteki `cost_bps` her sembolde; eski davranış) ya da "market" (sembolün piyasasına göre
  komisyon + kayma [+ vergi], `vela.engine.market_rules`) ya da "liquidity" (G-310: "market" gibi, ama hisselerde
  kayma her gün önceki günlerin oynaklığı ve dolar hacminden; az işlem gören hissede yüksek, `liquidity_slippage`).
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
from vela.engine.market_rules import (cost_profile, describe_cost, liquidity_slippage, restrict_price_limits,
                                     restrict_shorts, trade_cost_bps, uses_liquidity)

# 1 birim yerel paranın USD değeri: (kur sembolü, ters mi). USD/TRY ters çevrilir (1 TL = 1 / kur dolar).
FX_SYMBOLS = {"TRY": ("USDTRY=X", True), "EUR": ("EURUSD=X", False), "GBP": ("GBPUSD=X", False),
              "JPY": ("JPY=X", True)}  # JPY=X: USD/JPY


class Assumptions(BaseModel):
    """İstekle gelen test varsayımları; verilmeyen alan eski davranıştır."""
    model_config = ConfigDict(extra="forbid")

    execution: Literal["close", "next_open"] = "close"
    borrow_bps: float = Field(default=0.0, ge=0, le=5000)
    currency: Literal["local", "USD"] = "local"
    cash: Literal["none", "rate"] = "none"
    costs: Literal["fixed", "market", "liquidity"] = "fixed"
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
    if assumptions.currency == "USD":
        lines.append("- Para birimi: sonuçlar USD'ye çevrilerek ölçülür; sinyaller yerel fiyattan hesaplanır.")
    else:
        lines.append("- Para birimi: sonuçlar her sembolün kendi para biriminde ölçülür.")
    if assumptions.costs == "market":
        lines.append("- İşlem maliyeti: sembolün piyasasına göre komisyon ve kayma (ör. BIST hissesi 20, ABD hissesi 5 "
                     "baz puan) her alım ve satımda.")
    elif assumptions.costs == "liquidity":
        lines.append("- İşlem maliyeti: sembolün piyasasına göre komisyon ve kayma (ör. BIST hissesi 20, ABD hissesi 5 "
                     "baz puan); az işlem gören hissede kayma hacme göre artar (ör. günde 1 milyon $ işlem gören "
                     "hissede ~40, en çok 300 baz puan). Sık alım satım küçük hissede pahalıdır.")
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


def liquidity_cost(symbol: str, prices: pd.DataFrame, currency: str,
                   read_daily: Callable[[str], pd.DataFrame] | None) -> "float | pd.Series":
    """Hacme göre maliyet (G-310): hissede günlük seri (komisyon + hacme göre kayma [+ vergi]), diğerlerinde sabit.

    `prices`: `close` ve `volume` sütunları; kapanış `currency` cinsinden (dolar hacmi için kur çevrilir).
    Kur okunamazsa ya da hacim yoksa piyasanın sabit değeri (seri değil).
    """
    if not uses_liquidity(symbol) or "volume" not in prices or prices.empty:
        return trade_cost_bps(symbol)
    profile = cost_profile(symbol)
    rate = None
    if currency != "USD":
        if currency not in FX_SYMBOLS or read_daily is None:
            return trade_cost_bps(symbol)
        fx_symbol, inverse = FX_SYMBOLS[currency]
        try:
            fx = read_daily(fx_symbol)["close"].astype(float)
        except Exception:
            return trade_cost_bps(symbol)
        if fx.empty:
            return trade_cost_bps(symbol)
        fx = 1.0 / fx if inverse else fx
        rate = fx.reindex(fx.index.union(prices.index)).ffill().reindex(prices.index)  # o güne kadarki son kur
        if symbol.upper().endswith(".L"):  # Yahoo Londra hisselerini peni (GBp) ile verir: hacim 100 kat büyük çıkmasın
            rate = rate / 100.0
    slip = liquidity_slippage(prices["close"], prices["volume"], rate, float(profile["slippage"]))
    return slip + float(profile["commission"]) + float(profile.get("tax", 0.0))


def effective_cost(symbol: str, cost_bps: float, assumptions: Assumptions, prices: pd.DataFrame | None = None,
                   read_daily: Callable[[str], pd.DataFrame] | None = None) -> "float | pd.Series":
    """Sembolde kullanılan işlem maliyeti: "market"te piyasanın profili, "liquidity"de (G-310) hisselerde günlük
    seri (`prices` yerel fiyatlar, hacim dahil), yoksa istekteki sabit değer."""
    if assumptions.costs == "liquidity" and prices is not None:
        return liquidity_cost(symbol, prices, symbol_currency(symbol), read_daily)
    return trade_cost_bps(symbol) if assumptions.costs in ("market", "liquidity") else float(cost_bps)


def portfolio_cost(symbols, cost_bps: float, assumptions: Assumptions,
                   read_daily: Callable[[str], pd.DataFrame] | None = None,
                   local: dict[str, pd.DataFrame] | None = None) -> float | dict:
    """Portföy hesabının maliyeti: "market"te sembol başına sözlük, yoksa tek sayı (eski hesap).

    "liquidity"de (G-310) hisselerin değeri günlük seridir; `local` sembolün yerel fiyatlarıdır (bütün geçmiş: ilk
    günlerin de oynaklık ve hacim geçmişi olsun; USD ölçümünde de σ yerel fiyattan, sadece hacim dolara çevrilir).
    """
    if assumptions.costs == "fixed":
        return float(cost_bps)
    if assumptions.costs == "liquidity" and local is not None:
        return {symbol: liquidity_cost(symbol, local[symbol], symbol_currency(symbol), read_daily)
                for symbol in symbols}
    return {symbol: trade_cost_bps(symbol) for symbol in symbols}


def shown_cost(cost: "float | pd.Series") -> float:
    """Sonuçta ve geçmişte görünen tek değer: günlük seride dönemin ortalaması."""
    return round(float(cost.mean()), 2) if isinstance(cost, pd.Series) else float(cost)


def cost_note(symbols, assumptions: Assumptions, costs: dict | None = None) -> str | None:
    """Piyasaya göre maliyetin açıklaması (notlar): tek sembolde ayrıntılı, çok sembolde aralık.

    "liquidity"de `costs` (sembol → değer) verilirse hacme göre kaymanın dönem ortalaması yazılır.
    """
    if assumptions.costs == "fixed":
        return None
    symbols = list(symbols)
    if assumptions.costs == "liquidity":
        values = {symbol: (costs or {}).get(symbol, trade_cost_bps(symbol)) for symbol in symbols}
        if len(symbols) == 1:
            symbol = symbols[0]
            value = values[symbol]
            if not isinstance(value, pd.Series):
                return f"İşlem maliyeti piyasaya göre: {describe_cost(symbol)}; hacme göre kayma sadece hisselerde."
            return (f"İşlem maliyeti piyasaya ve hacme göre: {cost_profile(symbol)['label']}, ortalama "
                    f"{value.mean():.0f} bps (en az {value.min():.0f}, en çok {value.max():.0f}); az işlem gören "
                    "günlerde kayma yüksek.")
        means = sorted(shown_cost(value) for value in values.values())
        dear = sum(1 for symbol, value in values.items() if shown_cost(value) > trade_cost_bps(symbol) + 0.5)
        return (f"İşlem maliyeti piyasaya ve hacme göre: sembol başına ortalama {means[0]:.0f}–{means[-1]:.0f} bps; "
                f"{dear} sembolde düşük hacim yüzünden kayma piyasa değerinin üstünde.")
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
    currency = symbol_currency(symbol)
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
        raise ValueError(f"{symbol}: USD bazında ölçüm için kur verisi ({fx_symbol}) yüklenemedi.")
    rate = fx["close"].astype(float)
    rate = 1.0 / rate if inverse else rate
    aligned = rate.reindex(rate.index.union(index)).ffill().reindex(index)
    if aligned.isna().any():
        first = rate.index[0].date().isoformat()
        raise ValueError(f"{symbol}: kur verisi ({fx_symbol}) {first} tarihinde başlıyor; daha eski günler USD'ye çevrilemez.")
    return aligned


def usd_window(prices: pd.DataFrame, symbol: str, assumptions: Assumptions,
               read_daily: Callable[[str], pd.DataFrame]) -> tuple[pd.DataFrame, str | None]:
    """USD ölçümünde fiyatları kurun ilk gününden başlatır (gerçek veri 06.12: BIST 2000, USDTRY 2005).

    Dönem kısaldıysa (fiyatlar, not) döner; kısalmadıysa not None. Sembol kendi para biriminin dolar kuruysa
    (ör. USDTRY=X) ValueError: USD'ye çevrilince sabit 1 olur. Kur hiç yoksa fiyatlar aynen döner (hatayı `measured` verir).
    """
    if assumptions.currency != "USD" or prices.empty:
        return prices, None
    currency = symbol_currency(symbol)
    if currency == "USD" or currency not in FX_SYMBOLS:
        return prices, None
    fx_symbol = FX_SYMBOLS[currency][0]
    if symbol == fx_symbol:
        raise ValueError(f"{symbol} doların {currency} karşılığı; USD bazında ölçülünce sabit 1 olur. "
                         "Para birimi olarak 'yerel'i seçin.")
    try:
        fx = read_daily(fx_symbol)
    except Exception:
        return prices, None
    if fx.empty or prices.index[0] >= fx.index[0]:
        return prices, None
    first = fx.index[0]
    trimmed = prices[prices.index >= first]
    if trimmed.empty:
        raise ValueError(f"{symbol}: kur verisi ({fx_symbol}) {first.date().isoformat()} tarihinde başlıyor; "
                         "bu tarihten sonra fiyat yok, USD'ye çevrilemez.")
    trimmed.attrs = dict(prices.attrs)
    note = (f"USD ölçümü {first.date().isoformat()} tarihinde başladı: kur verisi ({fx_symbol}) o gün başlıyor, "
            f"önceki {len(prices) - len(trimmed)} gün USD'ye çevrilemez.")
    return trimmed, note


def measure_currency(symbol: str, assumptions: Assumptions) -> str:
    """Sonucun ölçüldüğü para birimi: USD ölçümünde USD, yoksa varlığın parası."""
    return "USD" if assumptions.currency == "USD" else symbol_currency(symbol)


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
    if assumptions.currency == "USD":
        rate = usd_per_unit(symbol, prices.index, read_daily)
        if rate is None:
            notes.append("Varlık zaten USD ile fiyatlanıyor; çevrim yapılmadı.")
        else:
            close, open_prices = close * rate, open_prices * rate
            notes.append(f"Sonuçlar USD bazında ({symbol_currency(symbol)} → USD); sinyaller yerel fiyattan hesaplandı.")
    options = {"execution": assumptions.execution, "borrow_bps": assumptions.borrow_bps}
    if assumptions.execution == "next_open":
        options["open_prices"] = open_prices
    risk_free = None
    if assumptions.cash == "rate":
        cash = cash_series(prices.index, symbol_currency(symbol), measure_currency(symbol, assumptions), usd_per_unit=rate)
        options["cash_returns"], risk_free = cash["idle"], cash["risk_free"]
        notes += cash["notes"]
    return Measure(close, options, risk_free, notes)
