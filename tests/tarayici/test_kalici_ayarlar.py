"""G-276: arayüz ayarları exe'nin gizli penceresinde de kalır: localStorage silinse de dosyadan geri gelir."""

import json
import os
from pathlib import Path


def wipe_and_reload(app):
    # Vela.exe'nin gizli penceresi kapanınca olan: tarayıcı saklaması boş açılır.
    app.page.wait_for_timeout(400)
    app.page.evaluate("() => localStorage.clear()")
    app.page.reload()
    app.wait_until_ready()


def test_theme_and_language_survive_a_wiped_browser_storage(app):
    app.open()
    app.page.evaluate("() => { localStorage.setItem('vela.tema', 'acik'); localStorage.setItem('vela.dil', 'en'); }")
    wipe_and_reload(app)
    assert app.page.evaluate("() => document.documentElement.dataset.tema") == "acik"
    app.page.wait_for_function("() => document.getElementById('sayfa-atolye').textContent === 'Strategy workshop'")
    saved = json.loads(Path(os.environ["VELA_ARAYUZ_AYAR_DOSYASI"]).read_text(encoding="utf-8"))
    assert saved["vela.tema"] == "acik" and saved["vela.dil"] == "en"
    assert app.problems == []


def test_removed_setting_is_removed_from_the_file_too(app):
    app.open()
    app.page.evaluate("() => localStorage.setItem('vela.saat', JSON.stringify({ zone: 'Asia/Tokyo' }))")
    app.page.wait_for_timeout(400)
    app.page.evaluate("() => localStorage.removeItem('vela.saat')")
    wipe_and_reload(app)
    assert app.page.evaluate("() => localStorage.getItem('vela.saat')") is None
    assert app.problems == []


def test_settings_from_an_older_browser_session_are_uploaded(app):
    # Tarayıcıda (eski sürümde) kalmış ayarlar ilk açılışta dosyaya da yazılır.
    app.page.add_init_script("localStorage.setItem('vela.secili_liste', 'BIST 100')")
    app.open()
    app.page.wait_for_function("""async () => (await (await fetch('/api/arayuz-ayarlari')).json())
        .ayarlar['vela.secili_liste'] === 'BIST 100'""")
    assert app.problems == []
