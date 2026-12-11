"""Yerleşik teknik göstergelerin kayıt sistemine eklenmesi (G-064; 08.12: ek göstergeler)."""

import pandas as pd

from vela.indicators.atr import atr as atr_fn
from vela.indicators.bollinger import bollinger as bollinger_fn
from vela.indicators.channels import donchian as donchian_fn, keltner as keltner_fn
from vela.indicators.macd import macd as macd_fn
from vela.indicators.moving_averages import ema as ema_fn, sma as sma_fn
from vela.indicators.oscillators import cci as cci_fn, stochastic as stochastic_fn, williams_r as williams_r_fn
from vela.indicators.registry import IndicatorDef, register
from vela.indicators.rsi import rsi as rsi_fn
from vela.indicators.trend import adx as adx_fn, ichimoku as ichimoku_fn
from vela.indicators.volume import obv as obv_fn

register(IndicatorDef(
    name="sma",
    func=lambda prices, window=20: pd.DataFrame({"sma": sma_fn(prices["close"], window=window)}),
    param_specs={"window": {"type": "int", "min": 1, "max": 500, "step": 1, "default": 20}},
    outputs=["sma"],
    display="fiyat",
    levels=(),
    title="Basit Hareketli Ortalama"
))

register(IndicatorDef(
    name="ema",
    func=lambda prices, window=20: pd.DataFrame({"ema": ema_fn(prices["close"], window=window)}),
    param_specs={"window": {"type": "int", "min": 1, "max": 500, "step": 1, "default": 20}},
    outputs=["ema"],
    display="fiyat",
    levels=(),
    title="Üstel Hareketli Ortalama"
))

register(IndicatorDef(
    name="rsi",
    func=lambda prices, window=14: pd.DataFrame({"rsi": rsi_fn(prices["close"], window=window)}),
    param_specs={"window": {"type": "int", "min": 2, "max": 200, "step": 1, "default": 14}},
    outputs=["rsi"],
    display="panel",
    levels=(30, 70),
    title="Göreceli Güç Endeksi"
))

register(IndicatorDef(
    name="macd",
    func=lambda prices, fast=12, slow=26, signal=9: macd_fn(prices["close"], fast=fast, slow=slow, signal=signal),
    param_specs={
        "fast": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 12},
        "slow": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 26},
        "signal": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 9},
    },
    outputs=["macd", "signal", "hist"],
    display="panel",
    levels=(),
    title="MACD"
))

register(IndicatorDef(
    name="bollinger",
    func=lambda prices, window=20, k=2.0: bollinger_fn(prices["close"], window=window, k=k),
    param_specs={
        "window": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 20},
        "k": {"type": "float", "min": 0.1, "max": 10.0, "step": 0.1, "default": 2.0},
    },
    outputs=["mid", "upper", "lower"],
    display="fiyat",
    levels=(),
    title="Bollinger Bantları"
))

register(IndicatorDef(
    name="atr",
    func=lambda prices, window=14: pd.DataFrame({"atr": atr_fn(prices["high"], prices["low"], prices["close"], window=window)}),
    param_specs={"window": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 14}},
    outputs=["atr"],
    display="panel",
    levels=(),
    title="Ortalama Gerçek Aralık"
))

register(IndicatorDef(
    name="donchian",
    func=lambda prices, window=20: donchian_fn(prices["high"], prices["low"], window=window),
    param_specs={"window": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 20}},
    outputs=["upper", "lower", "mid"],
    display="fiyat",
    levels=(),
    title="Donchian Kanalı"
))

register(IndicatorDef(
    name="keltner",
    func=lambda prices, window=20, atr_window=10, mult=2.0: keltner_fn(prices["high"], prices["low"], prices["close"], window=window, atr_window=atr_window, mult=mult),
    param_specs={
        "window": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 20},
        "atr_window": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 10},
        "mult": {"type": "float", "min": 0.1, "max": 10.0, "step": 0.1, "default": 2.0},
    },
    outputs=["mid", "upper", "lower"],
    display="fiyat",
    levels=(),
    title="Keltner Kanalı"
))

register(IndicatorDef(
    name="stochastic",
    func=lambda prices, k=14, d=3: stochastic_fn(prices["high"], prices["low"], prices["close"], k=k, d=d),
    param_specs={
        "k": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 14},
        "d": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 3},
    },
    outputs=["k", "d"],
    display="panel",
    levels=(20, 80),
    title="Stokastik Osilatör"
))

register(IndicatorDef(
    name="williams_r",
    func=lambda prices, window=14: pd.DataFrame({"williams_r": williams_r_fn(prices["high"], prices["low"], prices["close"], window=window)}),
    param_specs={"window": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 14}},
    outputs=["williams_r"],
    display="panel",
    levels=(-20, -80),
    title="Williams %R"
))

register(IndicatorDef(
    name="cci",
    func=lambda prices, window=20: pd.DataFrame({"cci": cci_fn(prices["high"], prices["low"], prices["close"], window=window)}),
    param_specs={"window": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 20}},
    outputs=["cci"],
    display="panel",
    levels=(-100, 100),
    title="Emtia Kanalı Endeksi"
))

register(IndicatorDef(
    name="adx",
    # İlk çıktı "adx": sütun verilmeyen eski kurallar (G-042) ADX çizgisini kullanıyordu.
    func=lambda prices, window=14: adx_fn(prices["high"], prices["low"], prices["close"], window=window)[
        ["adx", "plus_di", "minus_di"]],
    param_specs={"window": {"type": "int", "min": 1, "max": 200, "step": 1, "default": 14}},
    outputs=["adx", "plus_di", "minus_di"],
    display="panel",
    levels=(25,),
    title="Ortalama Yönsel Endeks"
))

register(IndicatorDef(
    name="ichimoku",
    func=lambda prices: ichimoku_fn(prices["high"], prices["low"], prices["close"]),
    param_specs={},
    outputs=["tenkan", "kijun", "senkou_a", "senkou_b"],
    display="fiyat",
    levels=(),
    title="Ichimoku Cloud"
))

register(IndicatorDef(
    name="obv",
    func=lambda prices: pd.DataFrame({"obv": obv_fn(prices["close"], prices["volume"])}),
    param_specs={},
    outputs=["obv"],
    display="panel",
    levels=(),
    title="On-Balance Volume"
))


# --- 08.12 (Yağız): ek göstergeler (vela.indicators.extra) ---------------------------------------------

from vela.indicators import extra  # noqa: E402

_WINDOW = lambda default, least=1, most=500: {  # noqa: E731
    "type": "int", "min": least, "max": most, "step": 1, "default": default}

register(IndicatorDef(
    name="wma",
    func=lambda prices, window=20: pd.DataFrame({"wma": extra.wma(prices["close"], window)}),
    param_specs={"window": _WINDOW(20)}, outputs=["wma"], display="fiyat",
    title="Ağırlıklı Hareketli Ortalama"))

register(IndicatorDef(
    name="hma",
    func=lambda prices, window=20: pd.DataFrame({"hma": extra.hma(prices["close"], window)}),
    param_specs={"window": _WINDOW(20, 2)}, outputs=["hma"], display="fiyat",
    title="Hull Hareketli Ortalaması"))

register(IndicatorDef(
    name="dema",
    func=lambda prices, window=20: pd.DataFrame({"dema": extra.dema(prices["close"], window)}),
    param_specs={"window": _WINDOW(20)}, outputs=["dema"], display="fiyat",
    title="Çift Üstel Hareketli Ortalama (DEMA)"))

register(IndicatorDef(
    name="tema",
    func=lambda prices, window=20: pd.DataFrame({"tema": extra.tema(prices["close"], window)}),
    param_specs={"window": _WINDOW(20)}, outputs=["tema"], display="fiyat",
    title="Üçlü Üstel Hareketli Ortalama (TEMA)"))

register(IndicatorDef(
    name="vwma",
    func=lambda prices, window=20: pd.DataFrame({"vwma": extra.vwma(prices["close"], prices["volume"], window)}),
    param_specs={"window": _WINDOW(20)}, outputs=["vwma"], display="fiyat",
    title="Hacim Ağırlıklı Hareketli Ortalama"))

register(IndicatorDef(
    name="psar",
    func=lambda prices, step=0.02, max_step=0.2: pd.DataFrame(
        {"psar": extra.psar(prices["high"], prices["low"], step, max_step)}),
    param_specs={
        "step": {"type": "float", "min": 0.001, "max": 0.5, "step": 0.001, "default": 0.02},
        "max_step": {"type": "float", "min": 0.01, "max": 1.0, "step": 0.01, "default": 0.2},
    },
    outputs=["psar"], display="fiyat", title="Parabolik SAR"))

register(IndicatorDef(
    name="supertrend",
    func=lambda prices, window=10, mult=3.0: pd.DataFrame(
        {"supertrend": extra.supertrend(prices["high"], prices["low"], prices["close"], window, mult)}),
    param_specs={"window": _WINDOW(10, 1, 200),
                 "mult": {"type": "float", "min": 0.1, "max": 10.0, "step": 0.1, "default": 3.0}},
    outputs=["supertrend"], display="fiyat", title="Supertrend"))

register(IndicatorDef(
    name="mfi",
    func=lambda prices, window=14: pd.DataFrame(
        {"mfi": extra.mfi(prices["high"], prices["low"], prices["close"], prices["volume"], window)}),
    param_specs={"window": _WINDOW(14, 1, 200)}, outputs=["mfi"], display="panel", levels=(20, 80),
    title="Para Akışı Endeksi (MFI)"))

register(IndicatorDef(
    name="cmf",
    func=lambda prices, window=20: pd.DataFrame(
        {"cmf": extra.cmf(prices["high"], prices["low"], prices["close"], prices["volume"], window)}),
    param_specs={"window": _WINDOW(20, 1, 200)}, outputs=["cmf"], display="panel", levels=(0,),
    title="Chaikin Para Akışı"))

register(IndicatorDef(
    name="roc",
    func=lambda prices, window=12: pd.DataFrame({"roc": extra.roc(prices["close"], window)}),
    param_specs={"window": _WINDOW(12, 1, 200)}, outputs=["roc"], display="panel", levels=(0,),
    title="Değişim Oranı (ROC)"))

register(IndicatorDef(
    name="momentum",
    func=lambda prices, window=10: pd.DataFrame({"momentum": extra.momentum(prices["close"], window)}),
    param_specs={"window": _WINDOW(10, 1, 200)}, outputs=["momentum"], display="panel", levels=(0,),
    title="Momentum"))

register(IndicatorDef(
    name="stoch_rsi",
    func=lambda prices, window=14, stoch_window=14, k=3, d=3: extra.stoch_rsi(prices["close"], window, stoch_window, k, d),
    param_specs={"window": _WINDOW(14, 2, 200), "stoch_window": _WINDOW(14, 1, 200),
                 "k": _WINDOW(3, 1, 50), "d": _WINDOW(3, 1, 50)},
    outputs=["k", "d"], display="panel", levels=(20, 80), title="Stokastik RSI"))

register(IndicatorDef(
    name="aroon",
    func=lambda prices, window=25: extra.aroon(prices["high"], prices["low"], window),
    param_specs={"window": _WINDOW(25, 1, 200)}, outputs=["aroon_up", "aroon_down"], display="panel",
    levels=(30, 70), title="Aroon"))

register(IndicatorDef(
    name="awesome",
    func=lambda prices, fast=5, slow=34: pd.DataFrame({"hist": extra.awesome(prices["high"], prices["low"], fast, slow)}),
    param_specs={"fast": _WINDOW(5, 1, 200), "slow": _WINDOW(34, 1, 200)}, outputs=["hist"], display="panel",
    levels=(0,), title="Awesome Oscillator"))

register(IndicatorDef(
    name="stddev",
    func=lambda prices, window=20: pd.DataFrame({"stddev": extra.stddev(prices["close"], window)}),
    param_specs={"window": _WINDOW(20, 2, 500)}, outputs=["stddev"], display="panel",
    title="Standart Sapma"))


# --- 11.12 (Yağız, G-171): ikinci paket -----------------------------------------------------------------

_PERIOD = {"type": "int", "min": 0, "max": 3, "step": 1, "default": 1}  # 0 gün, 1 hafta, 2 ay, 3 yıl
_FLOAT = lambda default, least=0.1, most=10.0: {  # noqa: E731
    "type": "float", "min": least, "max": most, "step": 0.1, "default": default}

register(IndicatorDef(
    name="vwap",
    func=lambda prices, period=1: pd.DataFrame({"vwap": extra.vwap(
        prices["high"], prices["low"], prices["close"], prices["volume"], period)}),
    param_specs={"period": _PERIOD}, outputs=["vwap"], display="fiyat",
    title="VWAP (dönem başından)"))

register(IndicatorDef(
    name="pivot",
    func=lambda prices, period=1: extra.pivot(prices["high"], prices["low"], prices["close"], period),
    param_specs={"period": _PERIOD}, outputs=["p", "r1", "s1", "r2", "s2"], display="fiyat",
    title="Pivot noktaları"))

register(IndicatorDef(
    name="bollinger_b",
    func=lambda prices, window=20, k=2.0: pd.DataFrame({"b": extra.bollinger_b(prices["close"], window, k)}),
    param_specs={"window": _WINDOW(20, 1, 500), "k": _FLOAT(2.0)}, outputs=["b"], display="panel",
    levels=(0, 1), title="Bollinger %B"))

register(IndicatorDef(
    name="bollinger_width",
    func=lambda prices, window=20, k=2.0: pd.DataFrame(
        {"genislik": extra.bollinger_width(prices["close"], window, k)}),
    param_specs={"window": _WINDOW(20, 1, 500), "k": _FLOAT(2.0)}, outputs=["genislik"], display="panel",
    title="Bollinger bant genişliği"))

register(IndicatorDef(
    name="chandelier",
    func=lambda prices, window=22, mult=3.0: extra.chandelier(
        prices["high"], prices["low"], prices["close"], window, mult),
    param_specs={"window": _WINDOW(22, 1, 200), "mult": _FLOAT(3.0)}, outputs=["long", "short"], display="fiyat",
    title="Chandelier çıkışı"))

register(IndicatorDef(
    name="squeeze",
    func=lambda prices, window=20, k=2.0, mult=1.5: extra.squeeze(
        prices["high"], prices["low"], prices["close"], window, k, mult),
    param_specs={"window": _WINDOW(20, 2, 200), "k": _FLOAT(2.0), "mult": _FLOAT(1.5)},
    outputs=["hist", "sikisma"], display="panel", levels=(0,), title="Sıkışma (Bollinger–Keltner)"))

register(IndicatorDef(
    name="hv",
    func=lambda prices, window=20, annual=252: pd.DataFrame({"hv": extra.hist_vol(prices["close"], window, annual)}),
    param_specs={"window": _WINDOW(20, 2, 500), "annual": _WINDOW(252, 1, 10000)}, outputs=["hv"], display="panel",
    title="Tarihsel oynaklık (yıllık %)"))

register(IndicatorDef(
    name="kama",
    func=lambda prices, window=10, fast=2, slow=30: pd.DataFrame(
        {"kama": extra.kama(prices["close"], window, fast, slow)}),
    param_specs={"window": _WINDOW(10, 1, 200), "fast": _WINDOW(2, 1, 100), "slow": _WINDOW(30, 1, 500)},
    outputs=["kama"], display="fiyat", title="Kaufman Uyarlanabilir Ortalama (KAMA)"))

register(IndicatorDef(
    name="zscore",
    func=lambda prices, window=20: pd.DataFrame({"zscore": extra.zscore(prices["close"], window)}),
    param_specs={"window": _WINDOW(20, 2, 500)}, outputs=["zscore"], display="panel", levels=(-2, 0, 2),
    title="Z-skor"))

register(IndicatorDef(
    name="linreg",
    func=lambda prices, window=50, mult=2.0: extra.linreg(prices["close"], window, mult),
    param_specs={"window": _WINDOW(50, 2, 500), "mult": _FLOAT(2.0)}, outputs=["mid", "upper", "lower"],
    display="fiyat", title="Doğrusal regresyon kanalı"))

register(IndicatorDef(
    name="ad",
    func=lambda prices: pd.DataFrame({"ad": extra.ad_line(prices["high"], prices["low"], prices["close"],
                                                          prices["volume"])}),
    param_specs={}, outputs=["ad"], display="panel", title="Birikim/Dağıtım (A/D) çizgisi"))
