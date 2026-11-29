"""Deney motoru: bir deney tanımını çalıştırır ve tekrar üretilebilir biçimde kaydeder (G-049, G-052, G-057).

Hesaplar arayüzle aynıdır (run_selected, G-019; sabit final sınırı G-045). Her deney experiments tablosuna
tanım, özet, kod sürümü (git commit) ve veri özetiyle yazılır ve deneme sayısına (trials, G-039) girer.
"""

import hashlib
import json
import math
import os
import subprocess
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path

from stratlab.batch import excess_return_stats
from stratlab.experiments.spec import spec_hash, validate_spec
from stratlab.metrics import annual_return, annual_volatility, max_drawdown, sharpe, total_return
from stratlab.results.db import _get_connection, log_trial
from stratlab.ui.logic import run_selected
from stratlab.validation.holdout import holdout_start

REPO_ROOT = Path(__file__).resolve().parents[3]

EXPERIMENTS_TABLE = """
CREATE TABLE IF NOT EXISTS experiments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT,
    spec TEXT,
    spec_hash TEXT,
    code_version TEXT,
    data_hash TEXT,
    period TEXT,
    metrics TEXT,
    bench_metrics TEXT,
    excess_stats TEXT,
    trial_id INTEGER
)
"""


def code_version() -> str:
    """Kodun git commit'i; çalışma klasöründe kaydedilmemiş değişiklik varsa sonuna '+degisiklik' eklenir.

    Git yoksa ya da klasör bir git deposu değilse "bilinmiyor".
    """
    try:
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=REPO_ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "bilinmiyor"
    return f"{head}+degisiklik" if dirty else head


def data_hash(close) -> str:
    """Kapanış serisinin (tarih ve değer) SHA-256 özeti."""
    text = "\n".join(f"{index.strftime('%Y-%m-%d')},{float(value)!r}" for index, value in close.items())
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _clean(value):
    """JSON için numpy sayılarını Python sayısına, NaN ve sonsuzu None'a çevirir."""
    if isinstance(value, dict):
        return {key: _clean(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(item) for item in value]
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def run_experiment(
    spec: dict,
    db_path: str,
    source=None,
    cache_dir: str | None = None,
    allow_final: bool = False,
) -> dict:
    """Deney tanımını çalıştırır, sonucu kaydeder ve döndürür.

    Döner: spec (doğrulanmış tanım), spec_hash, code_version, data_hash, period, end_used, metrics,
    bench_metrics (al-tut), excess_stats (al-tut'a göre fazla getiri, G-035), trial_id, experiment_id.
    period="final" ve allow_final=False -> ValueError.
    """
    if cache_dir is None:
        cache_dir = os.environ.get("STRATLAB_CACHE_DIR", ".cache/prices")

    validated = validate_spec(spec)
    period = validated["period"]
    if period == "final" and not allow_final:
        raise ValueError("Final dönemi sadece allow_final=True ile çalıştırılır (final testini insan onaylar).")

    end_used = validated["end"] or date.today().strftime("%Y-%m-%d")
    strategy = validated["strategy"]
    res = run_selected(
        ticker=validated["asset"],
        strategy=strategy["name"],
        start=validated["start"],
        end=end_used,
        cost_bps=validated["cost_bps"],
        source=source,
        cache_dir=cache_dir,
        period=period,
        params=strategy["params"],
        cutoff=holdout_start(),
        cash=validated["cash"],
        execution=validated["execution"],
        borrow_bps=validated["borrow_bps"],
    )

    strat_eq, bench_eq = res["strat_equity"], res["bench_equity"]
    metrics = _clean(res["metrics"])
    bench_metrics = _clean({
        "Toplam Getiri": total_return(bench_eq),
        "Yıllık Getiri": annual_return(bench_eq),
        "Yıllık Volatilite": annual_volatility(bench_eq),
        "Sharpe Oranı": metrics.get("Al-tut Sharpe Oranı", sharpe(bench_eq, cash_returns=res.get("cash_returns"))),
        "En Büyük Düşüş": max_drawdown(bench_eq),
    })
    ex_sr_daily, ex_skew, ex_kurt = excess_return_stats(strat_eq, bench_eq)
    excess_stats = _clean({"ex_sr_daily": ex_sr_daily, "ex_ret_skew": ex_skew, "ex_ret_kurt": ex_kurt,
                           "n_days": len(strat_eq)})

    created_at = datetime.now(timezone.utc).isoformat()
    s_hash = spec_hash(validated)
    version = code_version()
    d_hash = data_hash(res["prices"]["close"])

    trial_id = log_trial(db_path, {
        "created_at": created_at,
        "ticker": validated["asset"],
        "strategy": strategy["name"],
        "params": strategy["params"],
        "start": validated["start"],
        "end": end_used,
        "period": period,
        "source": "deney",
    })

    with closing(_get_connection(db_path)) as conn:
        conn.execute(EXPERIMENTS_TABLE)
        cursor = conn.execute(
            "INSERT INTO experiments (created_at, spec, spec_hash, code_version, data_hash, period, metrics,"
            " bench_metrics, excess_stats, trial_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                created_at,
                json.dumps(validated, sort_keys=True, ensure_ascii=False),
                s_hash,
                version,
                d_hash,
                period,
                json.dumps(metrics, ensure_ascii=False),
                json.dumps(bench_metrics, ensure_ascii=False),
                json.dumps(excess_stats, ensure_ascii=False),
                trial_id,
            ),
        )
        conn.commit()
        experiment_id = cursor.lastrowid

    return {
        "spec": validated,
        "spec_hash": s_hash,
        "code_version": version,
        "data_hash": d_hash,
        "period": period,
        "end_used": end_used,
        "metrics": metrics,
        "bench_metrics": bench_metrics,
        "excess_stats": excess_stats,
        "trial_id": trial_id,
        "experiment_id": experiment_id,
        "created_at": created_at,
    }
