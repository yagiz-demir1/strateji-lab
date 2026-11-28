"""Bütün testler için ortak ayarlar."""

import pytest


@pytest.fixture(autouse=True)
def in_test_mode(monkeypatch):
    """Test ortamında veritabanı ve cut-off ayarlarını yalıtır."""
    pass


@pytest.fixture(autouse=True)
def temporary_results_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_sonuclar.sqlite"
    monkeypatch.setenv("STRATLAB_DB", str(db_path))
    monkeypatch.setenv("STRATLAB_GRAFIK", "plotly")
    monkeypatch.setenv("STRATLAB_HOLDOUT_START", "")
    return db_path
