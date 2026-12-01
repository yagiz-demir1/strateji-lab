"""Deney motoru (G-049): deney tanımını çalıştırır, sonucu experiments tablosuna ve deneme sayısına kaydeder.

Her kayıtta kanonik tanım, özeti (spec_hash), kod sürümü (git commit) ve veri özeti (data_hash) bulunur;
aynı sonuç aylar sonra yeniden üretilebilir (YOL_HARITASI.md, ilke 6).
"""

import hashlib
import math
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

from stratlab.batch import excess_return_stats
from stratlab.experiments.spec import spec_hash, validate_spec
from stratlab.metrics import max_drawdown, sharpe, total_return
from stratlab.results.db import log_trial, save_experiment
from stratlab.ui.logic import run_selected
from stratlab.validation.holdout import holdout_start

_REPO_ROOT = Path(__file__).resolve().parents[3]


def code_version() -> str:
    """Kodun git commit'i; çalışma klasöründe kaydedilmemiş değişiklik varsa '+degisiklik' eklenir.

    git yoksa ya da depo dışında çalışılıyorsa "bilinmiyor".
    """
    try:
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=_REPO_ROOT, capture_output=True, text=True,
                             check=True, timeout=10).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=_REPO_ROOT,
                               capture_output=True, text=True, check=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "bilinmiyor"
    return f"{sha}+degisiklik" if dirty else sha


def data_hash(close: pd.Series) -> str:
    """Kapanış serisinin SHA-256'sı (tarih ve değer satırlarından; pandas sürümünden bağımsız)."""
    lines = (f"{pd.Timestamp(ts).isoformat()},{float(value)!r}" for ts, value in close.items())
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def _plain(value):
    """JSON'a uygun değer: NumPy sayısı → Python sayısı, NaN/sonsuz → None."""
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def run_experiment(spec: dict, db_path: str, source=None, cache_dir: str = ".cache/prices",
                   allow_final: bool = False) -> dict:
    """Deney tanımını çalıştırır ve kaydeder.

    Geliştirme dönemi sabit final sınırıyla (G-045) kesilir. period="final" ve allow_final=False → ValueError
    (hiçbir şey kaydedilmez). Her deney trials tablosuna da yazılır (source="deney"), böylece deflated Sharpe'ın
    deneme sayısına girer (G-039). Döner: kanonik tanım, özetler, kod sürümü, metrikler, al-tut metrikleri,
    fazla getiri istatistikleri (G-035), gün sayısı, ilk/son tarih, trial_id ve experiment_id.
    """
    canonical = validate_spec(spec)
    period = canonical["period"]
    if period == "final" and not allow_final:
        raise ValueError("Final dönemi deneyi izin olmadan çalıştırılamaz (allow_final=True / --allow-final).")

    strategy = canonical["strategy"]
    res = run_selected(
        ticker=canonical["asset"], strategy=strategy["name"], start=canonical["start"], end=canonical["end"],
        cost_bps=canonical["cost_bps"], source=source, cache_dir=cache_dir, period=period,
        cutoff=holdout_start(), strategy_spec=strategy,
    )
    strat_eq, bench_eq = res["strat_equity"], res["bench_equity"]
    ex_sr, ex_skew, ex_kurt = excess_return_stats(strat_eq, bench_eq)

    result = {
        "spec": canonical,
        "spec_hash": spec_hash(canonical),
        "code_version": code_version(),
        "data_hash": data_hash(res["full_close"]),
        "period": period,
        "metrics": {key: _plain(value) for key, value in res["metrics"].items()},
        "bench_metrics": {
            "Toplam Getiri": _plain(total_return(bench_eq)),
            "Sharpe Oranı": _plain(sharpe(bench_eq)),
            "En Büyük Düşüş": _plain(max_drawdown(bench_eq)),
        },
        "excess": {"sr_daily": _plain(ex_sr), "skew": _plain(ex_skew), "kurt": _plain(ex_kurt)},
        "n_days": int(len(strat_eq)),
        "first_date": strat_eq.index[0].date().isoformat(),
        "last_date": strat_eq.index[-1].date().isoformat(),
    }

    result["trial_id"] = log_trial(db_path, {
        "ticker": canonical["asset"], "strategy": strategy["name"], "params": strategy["params"],
        "start": canonical["start"], "end": canonical["end"], "period": period, "source": "deney",
    })
    metrics, bench = result["metrics"], result["bench_metrics"]
    result["experiment_id"] = save_experiment(db_path, {
        "spec": canonical, "spec_hash": result["spec_hash"], "code_version": result["code_version"],
        "data_hash": result["data_hash"], "period": period, "asset": canonical["asset"],
        "strategy": strategy["name"], "trial_id": result["trial_id"], "n_days": result["n_days"],
        "total_return": metrics["Toplam Getiri"], "sharpe": metrics["Sharpe Oranı"],
        "max_drawdown": metrics["En Büyük Düşüş"], "trades": metrics["İşlem Sayısı"],
        "hit_rate": metrics["İsabet Oranı"], "bench_total_return": bench["Toplam Getiri"],
        "bench_sharpe": bench["Sharpe Oranı"], "bench_max_drawdown": bench["En Büyük Düşüş"],
        "ex_sr_daily": ex_sr, "ex_ret_skew": ex_skew, "ex_ret_kurt": ex_kurt, "result": result,
    })
    return result
