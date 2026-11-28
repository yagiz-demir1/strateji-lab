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


def test_compare_page_period_selection(tmp_path):
    """Sayfa varsayılan olarak sadece geliştirme satırlarını gösterir; Final seçilince sadece final satırları ve uyarı görünür."""
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from stratlab.results.db import save_run

    db_path = str(tmp_path / "iki_donem.sqlite")
    base = {"grp": "bist", "strategy": "macd", "total_return": 0.1, "bench_total_return": 0.05,
            "bench_sharpe": 0.5, "max_drawdown": -0.1, "trades": 40, "n_days": 500,
            "sr_daily": 0.03, "ret_skew": 0.0, "ret_kurt": 3.0}
    save_run(db_path, {**base, "ticker": "THYAO.IS", "period": "gelistirme", "sharpe": 1.0})
    save_run(db_path, {**base, "ticker": "ASELS.IS", "period": "gelistirme", "sharpe": 0.8})
    save_run(db_path, {**base, "ticker": "THYAO.IS", "period": "final", "sharpe": 0.3})

    page_path = Path(__file__).parent.parent / "src" / "stratlab" / "ui" / "pages" / "1_Karsilastirma.py"
    at = AppTest.from_file(str(page_path), default_timeout=30)
    at.run()
    at.text_input(key="db_path_input").set_value(db_path).run()
    assert not at.exception

    period_box = at.sidebar.selectbox(key="period_select")
    assert period_box.value == "gelistirme"
    assert list(period_box.options) == ["Geliştirme", "Final"]
    table = at.dataframe[0].value
    assert len(table) == 2
    assert set(table["Dönem"]) == {"gelistirme"}
    assert not any("Final dönemi" in w.value for w in at.warning)

    period_box.set_value("final").run()
    assert not at.exception
    table = at.dataframe[0].value
    assert len(table) == 1
    assert set(table["Dönem"]) == {"final"}
    assert any("Final dönemi" in w.value for w in at.warning)


def test_compare_page_hides_missing_period(tmp_path):
    """Veritabanında sadece geliştirme dönemi varsa Final seçeneği listede görünmez."""
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from stratlab.results.db import save_run

    db_path = str(tmp_path / "tek_donem.sqlite")
    save_run(db_path, {"ticker": "AAPL", "grp": "nasdaq", "strategy": "macd", "period": "gelistirme",
                       "total_return": 0.1, "bench_total_return": 0.05, "sharpe": 1.0, "bench_sharpe": 0.5,
                       "max_drawdown": -0.1, "trades": 40, "n_days": 500})
    page_path = Path(__file__).parent.parent / "src" / "stratlab" / "ui" / "pages" / "1_Karsilastirma.py"
    at = AppTest.from_file(str(page_path), default_timeout=30)
    at.run()
    at.text_input(key="db_path_input").set_value(db_path).run()
    assert not at.exception
    assert list(at.sidebar.selectbox(key="period_select").options) == ["Geliştirme"]
