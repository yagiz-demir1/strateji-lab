'''Kural kurucu (özel strateji) modülü (G-042).'''

from dataclasses import dataclass, field
import pandas as pd
import numpy as np

from stratlab.indicators import sma, ema, rsi, macd, stochastic, williams_r, cci, adx


@dataclass
class IndicatorSpec:
    '''Gösterge veya fiyat serisi özellikleri.'''
    name: str
    params: dict = field(default_factory=dict)
    column: str | None = None


@dataclass
class Rule:
    '''Giriş veya çıkış kuralı tanımı.'''
    left: IndicatorSpec
    op: str  # ">", "<", "crosses_above", "crosses_below"
    right: IndicatorSpec | float | int


def _eval_indicator(prices: pd.DataFrame, spec: IndicatorSpec) -> pd.Series:
    '''IndicatorSpec tanımına göre fiyat veya gösterge serisi hesaplar.'''
    close = prices["close"]
    name = spec.name
    p = spec.params
    col = spec.column

    if name == "close":
        return close
    elif name == "sma":
        return sma(close, window=p.get("window", 20))
    elif name == "ema":
        return ema(close, window=p.get("window", 20))
    elif name == "rsi":
        return rsi(close, window=p.get("window", 14))
    elif name == "macd":
        df = macd(close, fast=p.get("fast", 12), slow=p.get("slow", 26), signal=p.get("signal", 9))
        target_col = col or "macd"
        return df[target_col]
    elif name == "stochastic":
        df = stochastic(prices["high"], prices["low"], close, k=p.get("k", 14), d=p.get("d", 3))
        target_col = col or "k"
        return df[target_col]
    elif name == "williams_r":
        return williams_r(prices["high"], prices["low"], close, window=p.get("window", 14))
    elif name == "cci":
        return cci(prices["high"], prices["low"], close, window=p.get("window", 20))
    elif name == "adx":
        df = adx(prices["high"], prices["low"], close, window=p.get("window", 14))
        target_col = col or "adx"
        return df[target_col]
    else:
        raise ValueError(f"Bilinmeyen gösterge adı: {name}")


def eval_rule(prices: pd.DataFrame, rule: Rule) -> pd.Series:
    '''Kuralın her gün için True/False değerlerini döndürür.'''
    left_s = _eval_indicator(prices, rule.left)
    
    if isinstance(rule.right, IndicatorSpec):
        right_s = _eval_indicator(prices, rule.right)
    else:
        right_s = pd.Series(float(rule.right), index=prices.index)

    op = rule.op
    if op == ">":
        return (left_s > right_s).fillna(False)
    elif op == "<":
        return (left_s < right_s).fillna(False)
    elif op == "crosses_above":
        prev_left = left_s.shift(1)
        prev_right = right_s.shift(1)
        cond = (prev_left <= prev_right) & (left_s > right_s)
        return cond.fillna(False)
    elif op == "crosses_below":
        prev_left = left_s.shift(1)
        prev_right = right_s.shift(1)
        cond = (prev_left >= prev_right) & (left_s < right_s)
        return cond.fillna(False)
    else:
        raise ValueError(f"Bilinmeyen operatör: {op}")


def rule_positions(prices: pd.DataFrame, entry: Rule, exit_rule: Rule) -> pd.Series:
    '''Giriş ve çıkış kurallarına göre durum korumalı pozisyon serisi (0 veya 1) üretir.'''
    entry_cond = eval_rule(prices, entry)
    exit_cond = eval_rule(prices, exit_rule)

    positions = np.zeros(len(prices), dtype=int)
    current_pos = 0

    for i in range(len(prices)):
        if entry_cond.iloc[i]:
            current_pos = 1
        elif exit_cond.iloc[i]:
            current_pos = 0
        positions[i] = current_pos

    return pd.Series(positions, index=prices.index)
