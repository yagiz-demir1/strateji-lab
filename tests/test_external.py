"""G-135: dış seriler mum tarihlerinde (`vela.data.external`); kabul testi `tests/kabul/test_kabul_g135.py`."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from vela.data import external


@pytest.fixture
def dirs(tmp_path):
    rates = tmp_path / "faiz"
    rates.mkdir()
    (rates / "TRY.csv").write_text("date,annual_pct\n2026-01-01,40.0\n2026-03-04,45.0\n", encoding="utf-8")
    macro = tmp_path / "makro"
    macro.mkdir()
    return {"rates_dir": rates, "macro_dir": macro}


def test_inflation_republished_old_period_does_not_replace_newer(tmp_path):
    macro = tmp_path / "makro"
    macro.mkdir()
    rows = [f"{p.date()},{100 * 1.01 ** i!r},{(p + pd.Timedelta(days=40)).date()}"
            for i, p in enumerate(pd.date_range("2024-01-01", "2025-03-01", freq="MS"))]
    rows.insert(0, "2023-12-01,99.0,2025-04-20")  # eski dönem geç yayımlanmış (ör. düzeltme)
    (macro / "tufe_tr.csv").write_text("period,value,published\n" + "\n".join(rows) + "\n", encoding="utf-8")
    out = external.on_bars("enflasyon:tufe_tr", pd.DatetimeIndex(["2025-04-21"]), macro_dir=macro,
                           rates_dir=tmp_path)
    assert out.iloc[0] == pytest.approx((1.01 ** 12 - 1) * 100)  # bilinen en geç dönem 2025-03


def test_external_accepts_time_zone_aware_days(dirs):
    days = pd.DatetimeIndex(["2026-03-03", "2026-03-04"]).tz_localize("Europe/Istanbul")
    assert external.on_bars("faiz:TRY", days, **dirs).tolist() == [40.0, 45.0]


def test_real_repository_series_have_values():
    """Depodaki gerçek dosyalar: 2025 sonunda her para biriminin faizi ve enflasyonu bilinir."""
    data = Path(__file__).resolve().parents[1] / "veri"
    day = pd.DatetimeIndex(["2025-12-31"])
    for item in external.available():
        value = external.on_bars(item["name"], day, rates_dir=data / "faiz", macro_dir=data / "makro").iloc[0]
        assert np.isfinite(value), item["name"]
