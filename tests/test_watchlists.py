"""İzleme listeleri modl testleri (G-067)."""

import json
import pandas as pd
import pytest

from stratlab.ui import watchlists


@pytest.fixture
def temp_watchlist_file(tmp_path, monkeypatch):
    path = tmp_path / "izleme" / "izleme_listeleri.json"
    monkeypatch.setenv("STRATLAB_IZLEME_DOSYASI", str(path))
    return path


def test_load_watchlists_initially_only_builtin(temp_watchlist_file):
    # Dosya yokken sadece yerleŘik listeler olmalı
    wl = watchlists.load_watchlists()
    assert "BIST30" in wl
    assert "DAX40" in wl
    assert "NASDAQ100" in wl
    assert "Emtia" in wl


def test_save_and_load_watchlist(temp_watchlist_file, monkeypatch):
    # load_symbols' mockla
    def mock_load():
        return pd.DataFrame({"symbol": ["THYAO.IS", "GARAN.IS"]})
    monkeypatch.setattr("stratlab.ui.watchlists.load_symbols", mock_load)

    watchlists.save_watchlist("Bankalar", ["GARAN.IS"])
    wl = watchlists.load_watchlists()
    assert "Bankalar" in wl
    assert wl["Bankalar"] == ["GARAN.IS"]

    # Tekrar kaydetme (gncelleme)
    watchlists.save_watchlist("Bankalar", ["GARAN.IS", "THYAO.IS"])
    wl = watchlists.load_watchlists()
    assert wl["Bankalar"] == ["GARAN.IS", "THYAO.IS"]


def test_save_watchlist_validation(temp_watchlist_file, monkeypatch):
    def mock_load():
        return pd.DataFrame({"symbol": ["THYAO.IS"]})
    monkeypatch.setattr("stratlab.ui.watchlists.load_symbols", mock_load)

    # BoŘ ad
    with pytest.raises(ValueError, match="boŘ olamaz"):
        watchlists.save_watchlist("", ["THYAO.IS"])

    with pytest.raises(ValueError, match="boŘ olamaz"):
        watchlists.save_watchlist("   ", ["THYAO.IS"])

    # YerleŘik ad
    with pytest.raises(ValueError, match="yerleŘik"):
        watchlists.save_watchlist("BIST30", ["THYAO.IS"])

    # Geersiz sembol
    with pytest.raises(ValueError, match="Geersiz sembol"):
        watchlists.save_watchlist("Test", ["YOK_BOYLE_BIR_SEMBOL"])


def test_delete_watchlist(temp_watchlist_file, monkeypatch):
    def mock_load():
        return pd.DataFrame({"symbol": ["THYAO.IS"]})
    monkeypatch.setattr("stratlab.ui.watchlists.load_symbols", mock_load)

    watchlists.save_watchlist("Silinecek", ["THYAO.IS"])
    assert "Silinecek" in watchlists.load_watchlists()

    watchlists.delete_watchlist("Silinecek")
    assert "Silinecek" not in watchlists.load_watchlists()


def test_cannot_delete_static_watchlist():
    for name in ("BIST30", "DAX40", "NASDAQ100", "Emtia"):
        with pytest.raises(ValueError, match="silinemez"):
            watchlists.delete_watchlist(name)


def test_grid_layout():
    assert watchlists.grid_layout(7, 3) == [[0, 1, 2], [3, 4, 5], [6]]
    assert watchlists.grid_layout(4, 2) == [[0, 1], [2, 3]]
    assert watchlists.grid_layout(1, 3) == [[0]]
    assert watchlists.grid_layout(0, 3) == []


def test_watchlist_atomic_save(temp_watchlist_file, monkeypatch):
    def mock_load():
        return pd.DataFrame({"symbol": ["THYAO.IS"]})
    monkeypatch.setattr("stratlab.ui.watchlists.load_symbols", mock_load)

    # Kayıt sonrası dosya geerli JSON olmalı
    watchlists.save_watchlist("Atomik", ["THYAO.IS"])
    assert temp_watchlist_file.is_file()

    with open(temp_watchlist_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data == {"Atomik": ["THYAO.IS"]}

    # Geici dosyalar kalmamalı
    assert sorted(p.name for p in temp_watchlist_file.parent.iterdir()) == [temp_watchlist_file.name]
