"""Sanal portföy günlüğü (forward journal) ve ileriye dönük test (G-053)."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from stratlab.data.loader import load_prices
from stratlab.data.universe import all_tickers
from stratlab.experiments.runner import code_version
from stratlab.ui.params import build_strategy

# 5 klasik strateji varsayılan parametreleri (G-014, G-015, G-016, G-038)
DEFAULT_PARAMS = {
    "ma_crossover": {"fast": 50, "slow": 200},
    "rsi_reversion": {"window": 14, "low": 30.0, "high": 70.0},
    "momentum_12_1": {"lookback": 252, "skip": 21},
    "bollinger_breakout": {"window": 20, "k": 2.0},
    "macd": {"fast": 12, "slow": 26, "signal": 9},
}

# 21 varlık x 5 strateji = 105 girdi
FORWARD_SET = [
    {"ticker": t, "strategy": s, "params": p}
    for t in all_tickers()
    for s, p in DEFAULT_PARAMS.items()
]


def record_signals(
    asof, journal_path="veri/ileri/gunluk.csv", source=None, cache_dir=None, entries=None
) -> int:    
    """Her girdi için asof günündeki sinyali hesaplar ve günlüğe ekler.

    Aynı (asof, ticker, strategy, params) kaydı varsa atlar (idempotency).
    Tatil günlerinde veri yoksa o varlığı atlar. cache_dir verilmezse environment
    değişkenine (STRATLAB_CACHE_DIR), o da yoksa .cache/prices klasörüne bakar.
    """
    if entries is None:
        entries = FORWARD_SET

    if cache_dir is None:
        cache_dir = os.environ.get("STRATLAB_CACHE_DIR", ".cache/prices")

    asof_ts = pd.Timestamp(asof)
    asof_str = asof_ts.strftime("%Y-%m-%d")
    jp = Path(journal_path)

    existing = set()
    if jp.exists() and jp.stat().st_size > 0:
        try:
            df_old = pd.read_csv(jp, dtype=str)
            if not df_old.empty and all(c in df_old.columns for c in ["asof", "ticker", "strategy", "params"]):
                existing = set(zip(df_old["asof"], df_old["ticker"], df_old["strategy"], df_old["params"]))
        except Exception:
            pass

    new_rows = []
    version = code_version()
    recorded_at = datetime.now(timezone.utc).isoformat()

    for entry in entries:
        ticker = entry["ticker"]
        strat_name = entry["strategy"]
        params = entry["params"]
        params_json = json.dumps(params, sort_keys=True)

        if (asof_str, ticker, strat_name, params_json) in existing:
            continue

        try:
            # Sinyal için asof tarihine kadarki veri yüklenir (end exclusive olduğu için +1 gün)
            end_load = (asof_ts + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            prices = load_prices(ticker, "2010-01-01", end_load, source=source, cache_dir=cache_dir)

            # Saat dilimi uyumu (prices.index aware ise asof_ts de aware olmalı)
            curr_asof = asof_ts
            if prices.index.tz is not None and curr_asof.tz is None:
                curr_asof = curr_asof.tz_localize(prices.index.tz)

            if curr_asof not in prices.index:
                continue

            close_price = float(prices.at[curr_asof, "close"])
            strat_func = build_strategy(strat_name, params)

            # Geleceğe bakmamak için sadece asof'a kadarki seriyi göndeririz
            pos_series = strat_func(prices.loc[:curr_asof, "close"])
            if pos_series.empty:
                continue
            last_pos = float(pos_series.iloc[-1])

            new_rows.append({
                "asof": asof_str,
                "ticker": ticker,
                "strategy": strat_name,
                "params": params_json,
                "position": last_pos,
                "close": close_price,
                "code_version": version,
                "recorded_at": recorded_at,
            })
        except Exception:
            continue

    if new_rows:
        df_new = pd.DataFrame(new_rows)
        jp.parent.mkdir(parents=True, exist_ok=True)
        header = not jp.exists() or jp.stat().st_size == 0
        df_new.to_csv(jp, mode="a", header=header, index=False)

    return len(new_rows)


def forward_equity(journal_path) -> pd.DataFrame:
    """Günlükteki ardışık kayıtlardan gerçekleşen getirileri ve sermaye eğrisini hesaplar.

    Getiri = önceki_pozisyon * (mevcut_kapanış / önceki_kapanış - 1)
    """
    jp = Path(journal_path)
    if not jp.exists() or jp.stat().st_size == 0:
        return pd.DataFrame(columns=["asof", "ticker", "strategy", "params", "strat_equity", "bench_equity"])

    df = pd.read_csv(journal_path, parse_dates=["asof"])
    if df.empty:
        return pd.DataFrame(columns=["asof", "ticker", "strategy", "params", "strat_equity", "bench_equity"])

    df = df.sort_values(["ticker", "strategy", "params", "asof"])

    all_results = []
    for (ticker, strat, params), group in df.groupby(["ticker", "strategy", "params"], sort=False):
        group = group.sort_values("asof")
        if len(group) < 2:
            res = pd.DataFrame({
                "asof": group["asof"],
                "ticker": ticker,
                "strategy": strat,
                "params": params,
                "strat_equity": 1.0,
                "bench_equity": 1.0,
            })
            all_results.append(res)
            continue

        closes = group["close"].to_numpy(dtype=float)
        positions = group["position"].to_numpy(dtype=float)

        # Getiri: önceki günün pozisyonu ile bugünkü değişim
        rets = positions[:-1] * (closes[1:] / closes[:-1] - 1.0)
        bench_rets = 1.0 * (closes[1:] / closes[:-1] - 1.0)

        strat_eq = np.insert(np.cumprod(1.0 + rets), 0, 1.0)
        bench_eq = np.insert(np.cumprod(1.0 + bench_rets), 0, 1.0)

        res = pd.DataFrame({
            "asof": group["asof"],
            "ticker": ticker,
            "strategy": strat,
            "params": params,
            "strat_equity": strat_eq,
            "bench_equity": bench_eq,
        })
        all_results.append(res)

    if not all_results:
        return pd.DataFrame(columns=["asof", "ticker", "strategy", "params", "strat_equity", "bench_equity"])

    return pd.concat(all_results, ignore_index=True)
