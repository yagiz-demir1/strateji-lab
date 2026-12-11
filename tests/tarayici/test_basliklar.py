"""11.12: Haberler → Başlıklar sayfası ve grafikte şirket bildirimi işaretleri (varsayılan kapalı)."""

import os
from pathlib import Path

from vela.data import news

ROWS = [
    {"id": "1", "source": "kap", "title": "THYAO Özel Durum Açıklaması: Yeni uçak siparişi",
     "url": "https://www.kap.org.tr/tr/Bildirim/1", "published_utc": "2026-11-20T07:15:00Z",
     "first_seen_utc": "2026-11-20T07:30:00Z"},
    {"id": "6", "source": "kap", "title": "THYAO Pay Alım Satım Bildirimi",
     "url": "https://www.kap.org.tr/tr/Bildirim/6", "published_utc": "2026-11-20T15:00:00Z",
     "first_seen_utc": "2026-11-20T15:05:00Z"},
    {"id": "2", "source": "kap", "title": "ASELS Yeni İş İlişkisi", "url": "https://www.kap.org.tr/tr/Bildirim/2",
     "published_utc": "2026-11-21T09:00:00Z", "first_seen_utc": "2026-11-21T09:10:00Z"},
    {"id": "3", "source": "fed", "title": "Federal Reserve issues FOMC statement",
     "url": "https://www.federalreserve.gov/a.htm", "published_utc": "2026-11-19T19:00:00Z",
     "first_seen_utc": "2026-11-19T20:00:00Z"},
]


def write_archive():
    folder = Path(os.environ["VELA_NEDENSELLIK_DIR"])
    folder.mkdir(parents=True, exist_ok=True)
    news.save(ROWS, folder / "haberler.csv")


def test_headlines_page_lists_filters_and_refreshes(app):
    write_archive()
    app.open("#THYAO.IS")
    app.page.click("#sayfa-haberler")
    app.page.click("#sayfa-basliklar")
    rows = app.page.locator("#basliklar-tablosu tbody tr")
    app.page.wait_for_function("() => document.querySelectorAll('#basliklar-tablosu tbody tr[data-kaynak]').length === 4")
    assert "ASELS" in rows.nth(0).inner_text()  # en yeni üstte
    assert not app.page.is_visible("#grafik")  # sayfa grafiğin yerine açılır
    assert "4 başlık" in app.page.inner_text("#basliklar-sayilar")
    link = app.page.locator("#basliklar-tablosu a", has_text="FOMC")
    assert link.get_attribute("href") == "https://www.federalreserve.gov/a.htm"
    assert link.get_attribute("target") == "_blank"

    app.page.check("#basliklar-sembol")
    app.page.wait_for_function("() => document.getElementById('basliklar-sayilar').innerText.startsWith('2 ')")
    assert "THYAO.IS" in app.page.inner_text("#basliklar-sembol-adi")
    app.page.uncheck("#basliklar-sembol")
    app.page.select_option("#basliklar-tur", "resmi")
    app.page.wait_for_function("() => document.getElementById('basliklar-sayilar').innerText.startsWith('1 ')")
    app.page.select_option("#basliklar-tur", "")
    app.page.fill("#basliklar-ara", "uçak")
    app.page.wait_for_function("() => document.getElementById('basliklar-sayilar').innerText.startsWith('1 ')")

    app.page.click("#basliklar-guncelle")
    app.page.wait_for_function("() => document.getElementById('basliklar-durum').innerText.includes('yeni başlık')")
    assert app.problems == []


def test_company_news_markers_are_off_by_default_and_toggle(app):
    write_archive()
    app.open("#THYAO.IS")
    layer = app.page.locator("#olay-katmani")
    assert app.page.get_attribute("#haber-isaretleri", "aria-pressed") == "false"
    assert app.page.locator(".olay-isareti.haber").count() == 0

    app.page.click("#haber-isaretleri")
    app.page.wait_for_function("() => document.getElementById('olay-katmani').dataset.haberSayisi === '1'")
    assert app.page.get_attribute("#haber-isaretleri", "aria-pressed") == "true"
    badge = app.page.locator(".olay-isareti.haber")
    badge.wait_for()
    assert badge.count() == 1  # aynı günün iki bildirimi tek işaret
    badge.click()
    popup = app.page.locator("#olay-detayi")
    assert "Şirket bildirimi" in popup.inner_text() and "(2)" in popup.inner_text()
    assert popup.locator("a.olay-haber").count() == 2

    app.page.reload()
    app.wait_until_ready()
    app.page.wait_for_function("() => document.getElementById('olay-katmani').dataset.haberSayisi === '1'")
    app.page.click("#haber-isaretleri")
    app.page.wait_for_function("() => document.querySelectorAll('.olay-isareti.haber').length === 0")
    assert layer.get_attribute("data-haber-sayisi") == "1"  # yerleşik ama gizli
    assert app.problems == []
