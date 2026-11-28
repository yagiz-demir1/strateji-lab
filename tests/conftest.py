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
    # G-043: arayüzün varsayılan grafiği TradingView tarzı; G-036/G-037 testleri Plotly grafiğini ölçtüğü için
    # testlerde varsayılan Plotly'dir. TradingView yolu tests/test_tv_chart.py'de açıkça seçilerek test edilir.
    monkeypatch.setenv("STRATLAB_GRAFIK", "plotly")
    # G-045: testlerdeki kısa sahte veride sabit final sınırı (2024-11-29) yerine kayan 2 yıl kullanılır.
    monkeypatch.setenv("STRATLAB_HOLDOUT_START", "")
    return db_path
