"""Dış veri katmanı (faiz, enflasyon, reel faiz) birleştirme testleri (G-135)."""

from pathlib import Path
import pandas as pd
import pytest
from vela.data import external


@pytest.fixture(autouse=True, scope="session")
def _cleanup_unwanted_cache():
    yield
    cache_dir = Path(".cache/prices")
    for filename in ["EURTRY=X.csv", "EURTRY=X.json"]:
        file_path = cache_dir / filename
        if file_path.exists():
            try:
                file_path.unlink()
            except OSError:
                pass


@pytest.fixture
def setup_data(tmp_path):
    rates_dir = tmp_path / "faiz"
    rates_dir.mkdir()
    (rates_dir / "TRY.csv").write_text("date,annual_pct\n2024-01-01,40.0\n2024-03-15,50.0\n", encoding="utf-8")

    macro_dir = tmp_path / "makro"
    macro_dir.mkdir()
    periods = pd.date_range("2023-01-01", "2024-06-01", freq="MS")
    rows = []
    for i, p in enumerate(periods):
        val = 100 * (1.02 ** i)
        pub = p + pd.Timedelta(days=45)
        rows.append(f"{p.date()},{val},{pub.date()}")

    (macro_dir / "tufe_tr.csv").write_text("period,value,published\n" + "\n".join(rows) + "\n", encoding="utf-8")

    return {"rates_dir": rates_dir, "macro_dir": macro_dir}


def test_available_returns_correct_format():
    """Katalog listesinin formatı ve içeriği doğru olmalı."""
    items = external.available()
    assert isinstance(items, list)
    assert len(items) == 10
    for item in items:
        assert "name" in item
        assert "title" in item
        assert item["unit"] == "%"

    names = [it["name"] for it in items]
    assert "faiz:TRY" in names
    assert "enflasyon:tufe_tr" in names
    assert "reel:TRY" in names


def test_on_bars_interest_rate(setup_data):
    """Politika faizi mum tarihlerine doğru yayılmalı."""
    idx = pd.to_datetime(["2023-12-31", "2024-01-01", "2024-03-14", "2024-03-15"])
    res = external.on_bars("faiz:TRY", idx, **setup_data)

    assert pd.isna(res.iloc[0])
    assert res.iloc[1] == 40.0
    assert res.iloc[2] == 40.0
    assert res.iloc[3] == 50.0


def test_on_bars_inflation_yoy(setup_data):
    """Yıllık enflasyon yayın tarihine göre hesaplanmalı."""
    expected_yoy = (1.02 ** 12 - 1) * 100

    idx = pd.to_datetime(["2024-02-14", "2024-02-15"])
    res = external.on_bars("enflasyon:tufe_tr", idx, **setup_data)

    assert pd.isna(res.iloc[0])
    assert res.iloc[1] == pytest.approx(expected_yoy)


def test_on_bars_real_rate(setup_data):
    """Reel faiz formülü doğru uygulanmalı."""
    idx = pd.to_datetime(["2024-03-15"])
    f = 50.0
    e = (1.02 ** 12 - 1) * 100
    expected_reel = ((1 + f / 100) / (1 + e / 100) - 1) * 100

    res = external.on_bars("reel:TRY", idx, **setup_data)
    assert res.iloc[0] == pytest.approx(expected_reel)


def test_on_bars_errors_and_empty():
    """Hatalı isimler ve boş indeks durumları."""
    with pytest.raises(ValueError, match="faiz:GBP"):
        external.on_bars("faiz:GBP", pd.DatetimeIndex(["2024-01-02"]))

    empty = external.on_bars("faiz:TRY", pd.DatetimeIndex([]))
    assert len(empty) == 0
    assert isinstance(empty, pd.Series)


def test_missing_files_return_nan(tmp_path):
    """Dosya yoksa hata vermemeli, NaN döndürmeli."""
    idx = pd.to_datetime(["2024-01-01"])
    res = external.on_bars("faiz:USD", idx, rates_dir=tmp_path)
    assert pd.isna(res.iloc[0])
