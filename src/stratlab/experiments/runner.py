"""Deney motoru ve sonuçları veritabanına kaydetme modülü (G-049)."""

from contextlib import closing
import hashlib
import json
import subprocess

from stratlab.results.db import _get_connection, log_trial
from stratlab.ui.logic import run_selected
from stratlab.validation.holdout import holdout_start
from stratlab.experiments.spec import validate_spec, spec_hash


def _get_code_version() -> str:
    """Mevcut git commit SHA'sını döndürür, bulunamazsa 'bilinmiyor' döner."""
    try:
        res = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
        return res.stdout.strip()
    except Exception:
        return "bilinmiyor"


def run_experiment(
    spec: dict,
    db_path: str,
    source=None,
    cache_dir: str = ".cache/prices",
    allow_final: bool = False,
) -> dict:
    """Deney tanımını çalıştırır, metrikleri hesaplar, veritabanına kaydeder ve sonuç sözlüğü döndürür."""
    validated = validate_spec(spec)
    period = validated["period"]

    if period == "final" and not allow_final:
        raise ValueError("Final dönemi deneyleri allow_final=True olmadan çalıştırılamaz.")

    # run_selected ile backtest çalıştır (G-045 cutoff dahil)
    res = run_selected(
        ticker=validated["asset"],
        strategy=validated["strategy"]["name"],
        start=validated["start"],
        end=validated["end"],
        cost_bps=validated["cost_bps"],
        source=source,
        cache_dir=cache_dir,
        period=period,
        cutoff=holdout_start(),
        params=validated["strategy"].get("params", {}),
    )

    metrics = res["metrics"]
    bench_metrics = res.get("bench_metrics", {})
    excess_stats = res.get("excess_stats", {})

    # Veri özeti (data_hash): kapanış serisinin SHA-256'sı
    close_series = res.get("close", res.get("strat_equity"))
    if hasattr(close_series, "to_string"):
        data_bytes = close_series.to_string().encode("utf-8")
    else:
        data_bytes = str(close_series).encode("utf-8")
    data_hash = hashlib.sha256(data_bytes).hexdigest()

    s_hash = spec_hash(validated)
    code_version = _get_code_version()
    created_at = res.get("created_at")

    # trials tablosuna deneme kaydı ekle (G-039 deneme sayımı için source='deney')
    trial_id = log_trial(
        db_path,
        {
            "ticker": validated["asset"],
            "strategy": validated["strategy"]["name"],
            "params": validated["strategy"].get("params", {}),
            "start": validated["start"],
            "end": validated["end"],
            "period": period,
            "source": "deney",
        },
    )

    # experiments tablosuna kaydet
    spec_str = json.dumps(validated, ensure_ascii=False)
    metrics_str = json.dumps(metrics, ensure_ascii=False)

    with closing(_get_connection(db_path)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS experiments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT,
                spec TEXT,
                spec_hash TEXT,
                code_version TEXT,
                data_hash TEXT,
                period TEXT,
                metrics TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO experiments (created_at, spec, spec_hash, code_version, data_hash, period, metrics)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            ,
            (res.get("created_at"), spec_str, s_hash, code_version, data_hash, period, metrics_str),
        )
        conn.commit()

    return {
        "spec_hash": s_hash,
        "code_version": code_version,
        "data_hash": data_hash,
        "period": period,
        "metrics": metrics,
        "bench_metrics": bench_metrics,
        "excess_stats": excess_stats,
        "trial_id": trial_id,
    }
