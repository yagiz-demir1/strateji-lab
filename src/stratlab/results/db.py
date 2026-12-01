"""SQLite veritabanı üzerinde backtest sonuçlarını, arayüz denemelerini ve deneyleri saklama ve okuma işlemleri (G-026, G-032, G-035, G-039, G-049)."""

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd


def _get_connection(db_path: str) -> sqlite3.Connection:
    """SQLite bağlantısı açar ve gerekirse runs, trials ve experiments tablolarını oluşturur veya eksik sütunları ekler."""
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT,
            ticker TEXT,
            grp TEXT,
            strategy TEXT,
            params TEXT,
            start TEXT,
            end TEXT,
            cost_bps REAL,
            period TEXT,
            total_return REAL,
            annual_return REAL,
            annual_volatility REAL,
            sharpe REAL,
            max_drawdown REAL,
            trades INTEGER,
            hit_rate REAL,
            bench_total_return REAL,
            bench_sharpe REAL,
            bench_max_drawdown REAL,
            n_days INTEGER,
            notes TEXT,
            error TEXT,
            sr_daily REAL,
            ret_skew REAL,
            ret_kurt REAL,
            ex_sr_daily REAL,
            ex_ret_skew REAL,
            ex_ret_kurt REAL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS trials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT,
            ticker TEXT,
            strategy TEXT,
            params TEXT,
            start TEXT,
            end TEXT,
            period TEXT,
            source TEXT
        )
        """
    )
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
            asset TEXT,
            strategy TEXT,
            trial_id INTEGER,
            n_days INTEGER,
            total_return REAL,
            sharpe REAL,
            max_drawdown REAL,
            trades INTEGER,
            hit_rate REAL,
            bench_total_return REAL,
            bench_sharpe REAL,
            bench_max_drawdown REAL,
            ex_sr_daily REAL,
            ex_ret_skew REAL,
            ex_ret_kurt REAL,
            result TEXT
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS experiments_spec_hash ON experiments (spec_hash)")
    # Eski veritabanlarında yeni sütunlar yoksa ekle (Migration)
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(runs)")
    columns = [row[1] for row in cursor.fetchall()]
    
    for col_name, col_type in [
        ("sr_daily", "REAL"),
        ("ret_skew", "REAL"),
        ("ret_kurt", "REAL"),
        ("ex_sr_daily", "REAL"),
        ("ex_ret_skew", "REAL"),
        ("ex_ret_kurt", "REAL"),
    ]:
        if col_name not in columns:
            conn.execute(f"ALTER TABLE runs ADD COLUMN {col_name} {col_type}")

    conn.commit()
    return conn


def _to_sql_value(value):
    """NumPy sayılarını Python sayısına çevirir.

    sqlite3, np.int64 gibi değerleri sayı yerine ham bayt (BLOB) olarak yazar; bu yüzden önce çevrilir.
    """
    if isinstance(value, np.generic):
        return value.item()
    return value


def save_run(db_path: str, run: dict) -> int:
    """Backtest sonuç sözlüğünü SQLite veritabanına kaydeder ve yeni kaydın id'sini döndürür.

    Veritabanının klasörü yoksa oluşturulur.
    """
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    created_at = run.get("created_at")
    if not created_at:
        created_at = datetime.now(timezone.utc).isoformat()

    params = run.get("params", {})
    if isinstance(params, dict):
        params_str = json.dumps(params, ensure_ascii=False)
    else:
        params_str = str(params)

    columns = [
        "created_at",
        "ticker",
        "grp",
        "strategy",
        "params",
        "start",
        "end",
        "cost_bps",
        "period",
        "total_return",
        "annual_return",
        "annual_volatility",
        "sharpe",
        "max_drawdown",
        "trades",
        "hit_rate",
        "bench_total_return",
        "bench_sharpe",
        "bench_max_drawdown",
        "n_days",
        "notes",
        "error",
        "sr_daily",
        "ret_skew",
        "ret_kurt",
        "ex_sr_daily",
        "ex_ret_skew",
        "ex_ret_kurt",
    ]

    values = [
        created_at,
        run.get("ticker"),
        run.get("grp"),
        run.get("strategy"),
        params_str,
        run.get("start"),
        run.get("end"),
        run.get("cost_bps"),
        run.get("period"),
        run.get("total_return"),
        run.get("annual_return"),
        run.get("annual_volatility"),
        run.get("sharpe"),
        run.get("max_drawdown"),
        run.get("trades"),
        run.get("hit_rate"),
        run.get("bench_total_return"),
        run.get("bench_sharpe"),
        run.get("bench_max_drawdown"),
        run.get("n_days"),
        run.get("notes"),
        run.get("error"),
        run.get("sr_daily"),
        run.get("ret_skew"),
        run.get("ret_kurt"),
        run.get("ex_sr_daily"),
        run.get("ex_ret_skew"),
        run.get("ex_ret_kurt"),
    ]

    placeholders = ", ".join(["?"] * len(columns))
    cols_str = ", ".join(columns)

    values = [_to_sql_value(v) for v in values]

    with closing(_get_connection(db_path)) as conn:
        cursor = conn.execute(
            f"INSERT INTO runs ({cols_str}) VALUES ({placeholders})",
            values,
        )
        conn.commit()
        return cursor.lastrowid


def load_runs(db_path: str) -> pd.DataFrame:
    """Veritabanındaki bütün runs kayıtlarını pandas DataFrame olarak döndürür.

    Dosya yoksa boş bir veritabanı oluşturmak yerine FileNotFoundError verir.
    """
    if not Path(db_path).exists():
        raise FileNotFoundError(f"Sonuç veritabanı bulunamadı: {db_path}")
    with closing(_get_connection(db_path)) as conn:
        return pd.read_sql_query("SELECT * FROM runs", conn)


def log_trial(db_path: str, trial: dict) -> int:
    """Arayüzde yapılan bir denemeyi trials tablosuna kaydeder ve ID döndürür (G-039)."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    created_at = trial.get("created_at")
    if not created_at:
        created_at = datetime.now(timezone.utc).isoformat()

    params = trial.get("params", {})
    if isinstance(params, dict):
        params_str = json.dumps(params, ensure_ascii=False)
    else:
        params_str = str(params)

    columns = ["created_at", "ticker", "strategy", "params", "start", "end", "period", "source"]
    values = [
        created_at,
        trial.get("ticker"),
        trial.get("strategy"),
        params_str,
        trial.get("start"),
        trial.get("end"),
        trial.get("period", "gelistirme"),
        trial.get("source", "arayuz"),
    ]

    placeholders = ", ".join(["?"] * len(columns))
    cols_str = ", ".join(columns)
    values = [_to_sql_value(v) for v in values]

    with closing(_get_connection(db_path)) as conn:
        cursor = conn.execute(
            f"INSERT INTO trials ({cols_str}) VALUES ({placeholders})",
            values,
        )
        conn.commit()
        return cursor.lastrowid


def count_trials(db_path: str, period: str) -> int:
    """Belirtilen dönem için trials tablosundaki arayüz denemesi sayısını döndürür (G-039)."""
    if not Path(db_path).exists():
        return 0
    with closing(_get_connection(db_path)) as conn:
        cursor = conn.execute(
            "SELECT COUNT(*) FROM trials WHERE period = ?",
            (period,),
        )
        row = cursor.fetchone()
        return int(row[0]) if row else 0


EXPERIMENT_COLUMNS = [
    "created_at", "spec", "spec_hash", "code_version", "data_hash", "period", "asset", "strategy", "trial_id",
    "n_days", "total_return", "sharpe", "max_drawdown", "trades", "hit_rate", "bench_total_return",
    "bench_sharpe", "bench_max_drawdown", "ex_sr_daily", "ex_ret_skew", "ex_ret_kurt", "result",
]


def save_experiment(db_path: str, record: dict) -> int:
    """Bir deney kaydını experiments tablosuna yazar ve id döndürür (G-049).

    Sözlük değerleri (spec, result) JSON metni olarak saklanır; eksik sütunlar NULL kalır.
    """
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    values = []
    for column in EXPERIMENT_COLUMNS:
        value = record.get(column)
        if column == "created_at" and not value:
            value = datetime.now(timezone.utc).isoformat()
        if isinstance(value, (dict, list)):
            value = json.dumps(value, ensure_ascii=False, sort_keys=True)
        values.append(_to_sql_value(value))

    with closing(_get_connection(db_path)) as conn:
        cursor = conn.execute(
            f"INSERT INTO experiments ({', '.join(EXPERIMENT_COLUMNS)}) VALUES ({', '.join('?' * len(values))})",
            values,
        )
        conn.commit()
        return cursor.lastrowid


def load_experiments(db_path: str) -> pd.DataFrame:
    """experiments tablosunu DataFrame olarak döndürür (G-049); veritabanı yoksa FileNotFoundError."""
    if not Path(db_path).exists():
        raise FileNotFoundError(f"Sonuç veritabanı bulunamadı: {db_path}")
    with closing(_get_connection(db_path)) as conn:
        return pd.read_sql_query("SELECT * FROM experiments ORDER BY id", conn)
