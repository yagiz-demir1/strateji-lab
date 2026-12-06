"""Windows'un ayırdığı dosya adları (CON.DE takılması, 06.12 gerçek veri denemesi)."""

import pandas as pd

from stratlab.data.filenames import safe_stem
from stratlab.data.loader import load_prices
from stratlab.data.store import store_path, write_prices


def test_reserved_names_get_a_prefix_others_unchanged():
    for name in ("CON.DE", "con.de", "PRN", "AUX.L", "NUL", "COM1.T", "LPT9"):
        assert safe_stem(name) == "_" + name
    for name in ("SAP.DE", "THYAO.IS", "^GSPC", "GC=F", "USDTRY=X", "CONT.DE", "COM.L", "COM10", "AUXX"):
        assert safe_stem(name) == name  # var olan önbellekler aynı adla kalır


def test_price_cache_and_store_use_safe_names(tmp_path):
    days = pd.date_range("2024-01-02", periods=5, freq="B")
    frame = pd.DataFrame({"Open": 1.0, "High": 1.0, "Low": 1.0, "Close": 1.0, "Volume": 1}, index=days)
    out = load_prices("CON.DE", "2024-01-01", "2024-01-10", source=lambda *a, **k: frame, cache_dir=str(tmp_path))
    assert len(out) == 5
    assert (tmp_path / "_CON.DE.csv").is_file() and not (tmp_path / "CON.DE.csv").exists()
    assert store_path("CON.DE", root=tmp_path).name == "_CON.DE.parquet"
    write_prices("CON.DE", frame, root=tmp_path)
    assert (tmp_path / "1d" / "_CON.DE.parquet").is_file()
