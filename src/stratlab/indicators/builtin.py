"""Yerleşik 14 teknik göstergenin kayıt sistemine eklenmesi (G-064)."""

import pandas as pd

from stratlab.indicators.atr import atr as atr_fn
from stratlab.indicators.bollinger import bollinger as bollinger_fn
from stratlab.indicators.channels import donchian as donchian_fn, keltner as keltner_fn
from stratlab.indicators.macd import macd as macd_fn
from stratlab.indicators.moving_averages import ema as ema_fn, sma as sma_fn
from stratlab.indicators.oscillators import cci as cci_fn, stochastic as stochastic_fn, williams_r as williams_r_fn
from stratlab.indicators.registry import IndicatorDef, register
from stratlab.indicators.rsi import rsi as rsi_fn
from stratlab.indicators.trend import adx as adx_fn, ichimoku as ichimoku_fn
from stratlab.indicators.volume import obv as obv_fn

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
