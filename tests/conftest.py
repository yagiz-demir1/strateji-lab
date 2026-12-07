"""Bütün testler için ortak ayarlar.

Arayüz her çalıştırmada denemeyi bir veritabanına yazar (G-039); testler depodaki
results/sonuclar.sqlite dosyasına yazmasın diye varsayılan yol geçici klasöre çevrilir.
"""

import pytest


@pytest.fixture(autouse=True)
def temporary_results_db(tmp_path, monkeypatch):
    """VELA_DB ortam değişkenini testin geçici klasöründeki bir veritabanına ayarlar."""
    db_path = tmp_path / "test_sonuclar.sqlite"
    monkeypatch.setenv("VELA_DB", str(db_path))
    # G-043: arayüzün varsayılan grafiği TradingView tarzı; G-036/G-037 testleri Plotly grafiğini ölçtüğü için
    # testlerde varsayılan Plotly'dir. TradingView yolu tests/test_tv_chart.py'de açıkça seçilerek test edilir.
    monkeypatch.setenv("VELA_GRAFIK", "plotly")
    # G-045: testlerdeki kısa sahte veride sabit final sınırı (2024-11-29) yerine kayan 2 yıl kullanılır.
    monkeypatch.setenv("VELA_HOLDOUT_START", "")
    # G-052: testler varsayılan olarak boş bir faiz klasörü görür; böylece eski sonuçlar değişmez.
    rates_dir = tmp_path / "empty_rates"
    rates_dir.mkdir(exist_ok=True)
    monkeypatch.setenv("VELA_FAIZ_DIR", str(rates_dir))
    # G-052: testler için temiz bir fiyat önbelleği klasörü kullanılır; stale veri engellenir.
    cache_dir = tmp_path / "test_cache"
    cache_dir.mkdir(exist_ok=True)
    monkeypatch.setenv("VELA_CACHE_DIR", str(cache_dir))
    # G-096: grafikteki çizimler depodaki veri/cizimler.json'a değil geçici dosyaya yazılır.
    monkeypatch.setenv("VELA_CIZIM_DOSYASI", str(tmp_path / "cizimler.json"))
    # G-098: testler gerçek Gemini anahtarlarını görmez (ortam değişkeni ya da depodaki anahtarlar.env).
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_UCRETLI_API_KEY", raising=False)
    monkeypatch.setenv("VELA_ANAHTAR_DOSYASI", str(tmp_path / "anahtarlar.env"))
    # G-103: kaydedilen stratejiler depodaki veri/stratejiler'e değil geçici klasöre yazılır.
    monkeypatch.setenv("VELA_STRATEJI_DIR", str(tmp_path / "stratejiler"))
    # G-105: izleme listeleri depodaki veri/izleme_listeleri.json'a değil geçici dosyaya yazılır.
    monkeypatch.setenv("VELA_IZLEME_DOSYASI", str(tmp_path / "izleme_listeleri.json"))
    # G-118: makro seriler depodaki veri/makro'dan değil geçici klasörden okunur (testler gerçek veriye bağlı olmasın).
    monkeypatch.setenv("VELA_MAKRO_DIR", str(tmp_path / "makro"))
    # G-133: alarmlar depodaki veri/alarmlar.json'a değil geçici dosyaya yazılır.
    monkeypatch.setenv("VELA_ALARM_DOSYASI", str(tmp_path / "alarmlar.json"))
    monkeypatch.setenv("VELA_GOSTERGE_DIR", str(tmp_path / "gostergeler"))  # 06.12: kendi göstergeleri
    monkeypatch.setenv("VELA_ILERI_DOSYASI", str(tmp_path / "ileri" / "gunluk.csv"))  # 06.12: ileri test günlüğü
    monkeypatch.setenv("VELA_KAGIT_DIR", str(tmp_path / "kagit"))  # 07.12: kağıt işlem kaydı
    monkeypatch.setenv("VELA_TAKVIM_DOSYASI", str(tmp_path / "takvim" / "takvim.csv"))  # 07.12: ekonomik takvim
    return db_path


def _no_internet(*args, **kwargs):
    raise RuntimeError(
        "Testler internete çıkmaz: sahte bir kaynak (source=...) verin ya da indirme fonksiyonunu monkeypatch ile değiştirin."
    )


@pytest.fixture(autouse=True)
def block_internet_downloads(monkeypatch):
    """Testlerde gerçek fiyat indirmesi yapılamaz (Claude, 2026-11-29).

    G-053'ün bir testi farkında olmadan yfinance'e gidiyordu: yavaş, ağ durumuna bağlı ve sonucu belirsiz.
    Gerçek indirme yolunu test eden test, fonksiyonu kendi içinde monkeypatch ile yeniden değiştirebilir.
    """
    monkeypatch.setattr("vela.data.loader._fetch_yfinance", _no_internet)
    try:
        import yfinance
    except ImportError:
        return
    monkeypatch.setattr(yfinance, "download", _no_internet)
