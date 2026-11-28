"""Karşılaştırma sayfasında deflated Sharpe ve DSR hesaplamaları için testler (G-033).

G-035'ten sonra bu testlerdeki sr_daily tabanlı değerler "DSR (mutlak)" sütunundadır.
"""

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from stratlab.results.db import save_run
from stratlab.ui.compare import add_deflated_sharpe, comparison_frame
from stratlab.validation.dsr import expected_max_sharpe, probabilistic_sharpe


def test_comparison_frame_includes_period_column():
    """comparison_frame çıktısında 'Dönem' sütunu bulunmalıdır."""
    runs = pd.DataFrame([
        {
            "id": 1,
            "ticker": "THYAO.IS",
            "grp": "bist",
            "strategy": "ma_crossover",
            "period": "gelistirme",
            "total_return": 0.20,
            "bench_total_return": 0.10,
            "sharpe": 1.2,
            "bench_sharpe": 0.8,
            "max_drawdown": -0.15,
            "trades": 35,
            "sr_daily": 0.05,
            "ret_skew": 0.1,
            "ret_kurt": 3.2,
            "n_days": 500,
            "error": None,
        }
    ])
    frame = comparison_frame(runs)
    assert "Dönem" in frame.columns
    assert frame.iloc[0]["Dönem"] == "gelistirme"


def test_add_deflated_sharpe_hand_calculated():
    """Elle hazırlanmış 3 satırda N=3, var_sr ve DSR değerleri G-031 fonksiyonlarıyla tam uyuşmalıdır."""
    runs = pd.DataFrame([
        {
            "id": 1,
            "ticker": "TICKER1",
            "grp": "bist",
            "strategy": "strat1",
            "period": "gelistirme",
            "total_return": 0.30,
            "bench_total_return": 0.10,
            "sharpe": 1.5,
            "bench_sharpe": 0.8,
            "max_drawdown": -0.10,
            "trades": 40,
            "sr_daily": 0.05,
            "ret_skew": 0.0,
            "ret_kurt": 3.0,
            "n_days": 500,
            "error": None,
        },
        {
            "id": 2,
            "ticker": "TICKER2",
            "grp": "bist",
            "strategy": "strat2",
            "period": "gelistirme",
            "total_return": 0.15,
            "bench_total_return": 0.10,
            "sharpe": 0.9,
            "bench_sharpe": 0.8,
            "max_drawdown": -0.12,
            "trades": 35,
            "sr_daily": 0.02,
            "ret_skew": 0.0,
            "ret_kurt": 3.0,
            "n_days": 500,
            "error": None,
        },
        {
            "id": 3,
            "ticker": "TICKER3",
            "grp": "bist",
            "strategy": "strat3",
            "period": "gelistirme",
            "total_return": -0.05,
            "bench_total_return": 0.10,
            "sharpe": -0.2,
            "bench_sharpe": 0.8,
            "max_drawdown": -0.25,
            "trades": 32,
            "sr_daily": -0.01,
            "ret_skew": 0.0,
            "ret_kurt": 3.0,
            "n_days": 500,
            "error": None,
        },
        {
            "id": 4,
            "ticker": "TICKER4",
            "grp": "bist",
            "strategy": "strat4",
            "period": "gelistirme",
            "total_return": 0.0,
            "bench_total_return": 0.0,
            "sharpe": 0.0,
            "bench_sharpe": 0.0,
            "max_drawdown": 0.0,
            "trades": 0,
            "sr_daily": np.nan,
            "ret_skew": np.nan,
            "ret_kurt": np.nan,
            "n_days": 500,
            "error": None,
        },
    ])

    frame = comparison_frame(runs)
    enriched = add_deflated_sharpe(frame, runs)

    assert "DSR" in enriched.columns
    assert "Anlamlı" in enriched.columns

    # N = 3 geçerli sr_daily olan satırlar
    # sr_daily değerleri: [0.05, 0.02, -0.01]
    # varyans (ddof=1): 0.0009
    expected_var = float(np.var([0.05, 0.02, -0.01], ddof=1))
    assert pytest.approx(expected_var, abs=1e-9) == 0.0009

    sr_star = expected_max_sharpe(3, expected_var)
    expected_dsr_1 = probabilistic_sharpe(0.05, sr_star, 500, 0.0, 3.0)

    row1 = enriched[enriched["Varlık"] == "TICKER1"].iloc[0]
    assert pytest.approx(row1["DSR (mutlak)"], abs=1e-9) == expected_dsr_1
    assert row1["Anlamlı"] == bool(expected_dsr_1 >= 0.95)

    # 4. satır (sr_daily boş olan) için DSR NaN ve Anlamlı False olmalı
    row4 = enriched[enriched["Varlık"] == "TICKER4"].iloc[0]
    assert pd.isna(row4["DSR (mutlak)"])
    assert row4["Anlamlı"] is False or row4["Anlamlı"] == False


def test_add_deflated_sharpe_deduplicates_runs():
    """Aynı ticker/strategy/period için birden fazla kayıt varsa tekrar edenler tek sayılmalıdır."""
    runs = pd.DataFrame([
        {
            "id": 1,
            "ticker": "TICKER1",
            "grp": "bist",
            "strategy": "strat1",
            "period": "gelistirme",
            "sr_daily": 0.01,
            "ret_skew": 0.0,
            "ret_kurt": 3.0,
            "n_days": 500,
            "error": None,
        },
        {
            "id": 2,
            "ticker": "TICKER1",
            "grp": "bist",
            "strategy": "strat1",
            "period": "gelistirme",
            "sr_daily": 0.05,
            "ret_skew": 0.0,
            "ret_kurt": 3.0,
            "n_days": 500,
            "error": None,
        },
        {
            "id": 3,
            "ticker": "TICKER2",
            "grp": "bist",
            "strategy": "strat2",
            "period": "gelistirme",
            "sr_daily": 0.02,
            "ret_skew": 0.0,
            "ret_kurt": 3.0,
            "n_days": 500,
            "error": None,
        },
    ])
    frame = comparison_frame(runs)
    enriched = add_deflated_sharpe(frame, runs)
    # Tekil satırlar: TICKER1 (id=2, sr=0.05), TICKER2 (id=3, sr=0.02) -> N = 2
    expected_var = float(np.var([0.05, 0.02], ddof=1))
    sr_star = expected_max_sharpe(2, expected_var)
    expected_dsr = probabilistic_sharpe(0.05, sr_star, 500, 0.0, 3.0)

    row1 = enriched[enriched["Varlık"] == "TICKER1"].iloc[0]
    assert pytest.approx(row1["DSR (mutlak)"], abs=1e-9) == expected_dsr


def test_compare_page_renders_dsr_summary_with_apptest(tmp_path):
    """Karşılaştırma sayfası açıldığında Deflated Sharpe özet satırı ve sütunları hatasız görünmelidir."""
    db_file = tmp_path / "test_sonuclar.sqlite"
    db_path = str(db_file)

    # Veritabanına test kayıtları ekle
    save_run(db_path, {
        "ticker": "THYAO.IS",
        "grp": "bist",
        "strategy": "ma_crossover",
        "period": "gelistirme",
        "total_return": 0.25,
        "annual_return": 0.20,
        "annual_volatility": 0.18,
        "sharpe": 1.4,
        "max_drawdown": -0.12,
        "trades": 35,
        "hit_rate": 0.55,
        "bench_total_return": 0.10,
        "bench_sharpe": 0.6,
        "bench_max_drawdown": -0.20,
        "n_days": 500,
        "sr_daily": 0.06,
        "ret_skew": 0.05,
        "ret_kurt": 3.1,
        "error": None,
    })

    at = AppTest.from_file("../src/stratlab/ui/pages/1_Karsilastirma.py")
    at.run()

    # db_path girdisini değiştir ve tekrar çalıştır
    at.text_input(key="db_path_input").set_value(db_path).run()

    assert not at.exception

    # Özet satırının altında 'Deflated Sharpe ≥ 0,95: X / N' kontrolü
    subheaders = [s.value for s in at.subheader]
    dsr_summaries = [s for s in subheaders if "Deflated Sharpe ≥ 0,95:" in s]
    assert len(dsr_summaries) == 1
    assert "/" in dsr_summaries[0]
