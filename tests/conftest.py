"""Bütün testler için ortak ayarlar.

Arayüz her çalıştırmada denemeyi bir veritabanına yazar (G-039); testler depodaki
results/sonuclar.sqlite dosyasına yazmasın diye varsayılan yol geçici klasöre çevrilir.
"""

import pytest


@pytest.fixture(autouse=True)
def temporary_results_db(tmp_path, monkeypatch):
    """STRATLAB_DB ortam değişkenini testin geçici klasöründeki bir veritabanına ayarlar."""
    db_path = tmp_path / "test_sonuclar.sqlite"
    monkeypatch.setenv("STRATLAB_DB", str(db_path))
    return db_path
