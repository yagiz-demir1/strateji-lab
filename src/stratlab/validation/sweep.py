"""Parametre taraması (grid search) ve optimizasyonlu kayan pencere modülü (G-060)."""

import math
import itertools
from typing import Any

import pandas as pd

from stratlab.engine.backtest import run_backtest
from stratlab.metrics.basic import sharpe
from stratlab.results.db import log_trial
from stratlab.strategies.registry import get as get_strategy
from stratlab.validation.walkforward import walk_forward

# 5 klasik strateji için varsayılan küçük ızgaralar
DEFAULT_GRIDS = {
    "ma_crossover": {"fast": [10, 20, 50], "slow": [100, 150, 200], "ma_type": ["sma", "ema"]},
    "rsi_reversion": {"window": [7, 14, 21], "low": [20, 30], "high": [70, 80]},
    "momentum_12_1": {"lookback": [126, 252], "skip": [5, 21]},
    "bollinger_breakout": {"window": [10, 20, 40], "k": [1.5, 2.0, 2.5]},
    "macd": {"fast": [8, 12], "slow": [21, 26], "signal": [5, 9]},
}


def param_grid(strategy: str, grid: dict[str, list[Any]] | None = None) -> list[dict[str, Any]]:
    """Izgaranın bütün kombinasyonlarını sabit sırada döndürür.

    - 'fast' ve 'slow' birlikte varsa 'fast < slow' olmayanlar atlanır.
    - Her kombinasyon stratejinin 'param_specs' sınırları içinde olmalı (ValueError).
    """
    if grid is None:
        grid = DEFAULT_GRIDS.get(strategy, {})

    if not grid:
        return [{}]

    # Strateji tanımından parametre sınırlarını al
    specs = get_strategy(strategy).param_specs

    # Sabit sıra için anahtarları sırala
    keys = sorted(grid.keys())
    values_list = [grid[k] for k in keys]

    # Bütün kombinasyonları üret
    combinations = [dict(zip(keys, v)) for v in itertools.product(*values_list)]

    valid_combos = []
    for combo in combinations:
        # 1. Sınır kontrolü (param_specs)
        for k, v in combo.items():
            if k in specs:
                s = specs[k]
                if s.get("type") == "select" and v not in s.get("options", []):
                    raise ValueError(f"Parametre {k} ({v!r}), {strategy} için geçerli değil: {s.get('options')}")
                if s.get("type") in ("int", "float"):
                    if "min" in s and v < s["min"]:
                        raise ValueError(f"Parametre {k} ({v}), {strategy} için minimum değerden ({s['min']}) küçük.")
                    if "max" in s and v > s["max"]:
                        raise ValueError(f"Parametre {k} ({v}), {strategy} için maksimum değerden ({s['max']}) büyük.")

        # 2. fast < slow kısıtı (varsa)
        if "fast" in combo and "slow" in combo:
            if not (combo["fast"] < combo["slow"]):
                continue

        valid_combos.append(combo)

    return valid_combos


class OptimizedModel:
    """Eğitim verisinde en iyi parametreyi seçen model (walk-forward uyumlu).

    Denenen kombinasyon sayısını 'trials' alanında toplar.
    """

    def __init__(
        self, 
        strategy: str, 
        grid: dict[str, list[Any]] | None = None, 
        cost_bps: float = 10.0,
        db_path: str | None = None,
        ticker: str | None = None,
    ):
        self.strategy = strategy
        self.grid = grid
        self.cost_bps = cost_bps
        self.db_path = db_path
        self.ticker = ticker
        self.trials = 0

    def fit(self, train_prices: pd.DataFrame) -> dict[str, Any]:
        """Eğitim verisinde Sharpe oranı en yüksek olan parametre setini bulur.

        Eşitlik durumunda ızgara sırasındaki ilk eleman seçilir.
        """
        combos = param_grid(self.strategy, self.grid)
        strat_func = get_strategy(self.strategy).func

        best_params = combos[0] if combos else {}
        best_value = -math.inf

        for params in combos:
            self.trials += 1

            # Veritabanına kaydet (tarama denemesi olarak)
            if self.db_path:
                log_trial(self.db_path, {
                    "ticker": self.ticker or "unknown",
                    "strategy": self.strategy,
                    "params": params,
                    "start": train_prices.index[0].strftime("%Y-%m-%d"),
                    "end": train_prices.index[-1].strftime("%Y-%m-%d"),
                    "period": "gelistirme",
                    "source": "tarama"
                })

            # Backtest çalıştır ve Sharpe hesapla
            pos = strat_func(train_prices, **params)
            res = run_backtest(train_prices["close"], pos, cost_bps=self.cost_bps)
            val = sharpe(res["equity"])

            # Sharpe NaN veya None ise en kötü değer kabul edilir
            if val is None or math.isnan(val):
                val = -math.inf

            if val > best_value:
                best_value = val
                best_params = params

        return best_params

    def positions(self, prices: pd.DataFrame, params: dict[str, Any]) -> pd.Series:
        """Kayıtlı strateji fonksiyonunu çağırır."""
        return get_strategy(self.strategy).func(prices, **params)


def optimized_walk_forward(
    prices: pd.DataFrame,
    strategy: str,
    splits: list[tuple[pd.DatetimeIndex, pd.DatetimeIndex]],
    grid: dict[str, list[Any]] | None = None,
    cost_bps: float = 10.0,
    db_path: str | None = None,
    ticker: str | None = None,
) -> dict[str, Any]:
    """Optimizasyonlu (parametre taramalı) kayan pencere analizi.

    Döner: 'walk_forward' sonucu ve toplam 'trials' sayısı.
    """
    model = OptimizedModel(strategy, grid, cost_bps, db_path, ticker)
    result = walk_forward(prices, model, splits, cost_bps)
    result["trials"] = model.trials
    return result
