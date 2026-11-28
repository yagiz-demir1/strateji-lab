"""Getiri istatistikleri ve sr_daily, ret_skew, ret_kurt saklama testleri (G-032)."""

import sqlite3
import pandas as pd
import pytest
from stratlab.results.db import save_run, load_runs
from stratlab.batch import run_batch
from stratlab.ui.logic import run_selected


def test_return_stats_migration_and_fields(tmp_path):
    """runs tablosuna sr_daily, ret_skew, ret_kurt sütunlarının eklendiğini ve eski şemadan kalanların korunduğunu test eder."""
    db_path = str(tmp_path / "old_style.sqlite")

    # 1. Eski şemayı taklit et (yeni sütunlar olmadan manuel tablo oluştur)
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE runs (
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
            error TEXT
        )
        """
    )
    # Eski bir satır ekle
    conn.execute(
        "INSERT INTO runs (ticker, strategy, total_return) VALUES ('AAPL', 'ma_crossover', 0.15)"
    )
    conn.commit()
    conn.close()

    # 2. save_run veya load_runs çağrıldığında otomatik ALTER TABLE çalışmalı ve eski satır korunmalı
    runs_df = load_runs(db_path)
    assert len(runs_df) == 1
    assert runs_df.iloc[0]["total_return"] == 0.15
    assert "sr_daily" in runs_df.columns
    assert "ret_skew" in runs_df.columns
    assert "ret_kurt" in runs_df.columns
    assert pd.isna(runs_df.iloc[0]["sr_daily"])

    # 3. Yeni bir kayıt ekle
    new_run = {
        "ticker": "AAPL",
        "strategy": "ma_crossover",
        "total_return": 0.20,
        "sr_daily": 0.05,
        "ret_skew": 0.1,
        "ret_kurt": 3.2,
    }
    new_id = save_run(db_path, new_run)
    assert new_id > 1

    updated_runs = load_runs(db_path)
    assert len(updated_runs) == 2
    new_row = updated_runs[updated_runs["id"] == new_id].iloc[0]
    assert new_row["sr_daily"] == 0.05
    assert new_row["ret_skew"] == 0.1
    assert new_row["ret_kurt"] == 3.2


def _wave_source(ticker, start, end):
    """Sahte kaynak: 1300 iş günlük dalgalı fiyat serisi üretir."""
    import numpy as np
    dates = pd.bdate_range(start, periods=1300)
    close = 100 + 10 * np.sin(np.arange(1300) / 8.0) + np.arange(1300) * 0.05
    return pd.DataFrame(
        {"open": close, "high": close, "low": close, "close": close, "volume": 1000}, index=dates
    )


def test_batch_saves_exact_return_stats(tmp_path):
    """run_batch tarafından kaydedilen sr_daily, ret_skew, ret_kurt değerleri doğrudan run_selected hesaplamasıyla birebir eşleşmelidir."""
    db_path = str(tmp_path / "batch_stats.sqlite")

    runs = run_batch(
        tickers=["AAPL"],
        strategies=["ma_crossover"],
        start="2023-01-01",
        end="2024-03-01",
        cost_bps=10.0,
        db_path=db_path,
        source=_wave_source,
        cache_dir=str(tmp_path / "cache"),
        final=False,
    )

    assert len(runs) == 1
    row = runs.iloc[0]

    # run_selected ile aynı veriyi ve dönemi alıp doğrudan hesaplayalım
    res = run_selected(
        ticker="AAPL",
        strategy="ma_crossover",
        start="2023-01-01",
        end="2024-03-01",
        cost_bps=10.0,
        source=_wave_source,
        cache_dir=str(tmp_path / "cache"),
        period="gelistirme",
    )

    strat_eq = res["strat_equity"]
    rets = strat_eq.pct_change().dropna()

    expected_sr_daily = float(rets.mean() / rets.std())
    expected_skew = float(rets.skew())
    expected_kurt = float(rets.kurt() + 3.0)

    assert pytest.approx(row["sr_daily"], abs=1e-12) == expected_sr_daily
    assert pytest.approx(row["ret_skew"], abs=1e-12) == expected_skew
    assert pytest.approx(row["ret_kurt"], abs=1e-12) == expected_kurt
