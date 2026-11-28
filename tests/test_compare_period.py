'''Karşılaştırma sayfasında dönem seçimi (G-034) için testler.'''

import pandas as pd
import pytest
from stratlab.ui.compare import comparison_frame


def test_comparison_frame_period_filtering():
    '''comparison_frame fonksiyonunun period parametresiyle doğru filtreleme yaptığını test eder.'''
    runs_data = pd.DataFrame({
        "ticker": ["THYAO.IS", "THYAO.IS", "AAPL"],
        "strategy": ["ma_crossover", "ma_crossover", "rsi_reversion"],
        "period": ["gelistirme", "final", "gelistirme"],
        "total_return": [0.1, 0.2, 0.15],
        "bench_total_return": [0.05, 0.08, 0.06],
        "sharpe": [1.0, 1.5, 1.2],
        "bench_sharpe": [0.5, 0.6, 0.55],
        "max_drawdown": [-0.1, -0.15, -0.12],
        "trades": [35, 40, 32],
        "error": [None, None, None],
        "grp": ["bist", "bist", "nasdaq"],
    })

    # period=None iken bütün satırlar döner (mevcut davranış)
    df_all = comparison_frame(runs_data, period=None)
    assert len(df_all) == 3

    # period="final" iken sadece final satırı döner
    df_final = comparison_frame(runs_data, period="final")
    assert len(df_final) == 1
    assert df_final.iloc[0]["Dönem"] == "final"

    # period="gelistirme" iken sadece geliştirme satırları döner
    df_dev = comparison_frame(runs_data, period="gelistirme")
    assert len(df_dev) == 2
    assert (df_dev["Dönem"] == "gelistirme").all()
