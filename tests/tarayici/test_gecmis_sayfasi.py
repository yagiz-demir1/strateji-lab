"""G-117: sonuç geçmişi sayfası (testler kendiliğinden kaydedilir; karşılaştırma, kodu açma, silme)."""

import re

ROWS = "#gecmis-tablosu tbody tr[data-id]"
SECOND = ('@strateji(ad="Dip alımı", parametreler={"n": 14})\ndef d(f, g, p):\n'
          '    return g.rsi(p.n) < 40, g.rsi(p.n) > 60\n')


def clear_history(app):
    """Sunucu bütün tarayıcı testlerinde ortak: önceki testlerin kayıtları silinir."""
    app.page.evaluate("""async () => {
      const rows = await (await fetch('/api/history?limit=1000')).json();
      for (const row of rows) await fetch(`/api/history/${row.id}`, { method: 'DELETE' });
    }""")


def run_test(app, code=None):
    if code is not None:
        app.page.fill("#strateji-kodu", code)
    app.page.click("#strateji-test-et")
    app._wait("() => document.getElementById('strateji-durum').dataset.durum === 'tamam'", None, 60_000,
              "Strateji testi bitmedi")
    app.page.evaluate("() => { document.getElementById('strateji-durum').dataset.durum = 'bos'; }")


def open_history(app, count):
    app.page.click("#sayfa-gecmis")
    app.page.wait_for_selector("#gecmis", state="visible")
    app._wait("(n) => document.querySelectorAll('#gecmis-tablosu tbody tr[data-id]').length === n", count, 10_000,
              f"Geçmişte {count} kayıt görünmedi")


def test_tests_are_recorded_and_can_be_compared(app):
    app.open()
    clear_history(app)
    app.page.click("#sayfa-gecmis")
    app.page.wait_for_function("() => document.getElementById('gecmis-tablosu').innerText.includes('Henüz kayıt yok')")
    assert app.page.is_disabled("#gecmis-karsilastir")
    app.page.click("#gecmis-geri")

    run_test(app)
    run_test(app, SECOND)
    open_history(app, 2)
    first = app.page.locator(ROWS).nth(0).inner_text()
    assert "Dip alımı" in first and "Tek sembol" in first and "Geliştirme" in first  # en yeni üstte
    assert "Ortalama kesişimi" in app.page.locator(ROWS).nth(1).inner_text()

    app.page.locator(ROWS).nth(0).click()  # satıra tıklamak seçer
    assert app.page.is_disabled("#gecmis-karsilastir")
    app.page.locator(f"{ROWS} input[type=checkbox]").nth(1).check()
    assert app.page.inner_text("#gecmis-karsilastir") == "Karşılaştır (2)"
    app.page.click("#gecmis-karsilastir")
    app.page.wait_for_selector("#karsilastirma-tablosu")
    headers = app.page.locator("#karsilastirma-tablosu thead th").all_text_contents()
    assert "Deflated Sharpe" in headers and "Fark" in headers and "Varsayımlar" in headers
    assert "Reel" in headers and "Al-tut reel" in headers
    rows = app.page.locator("#karsilastirma-tablosu tbody tr")
    assert rows.count() == 2 and "Dip alımı" in rows.nth(0).inner_text() and "n=14" in rows.nth(0).inner_text()
    assert "aynı gün kapanışı" in rows.nth(1).inner_text()  # ekranın varsayılanı (06.12)
    # Deneme sayısı sunucudaki bütün denemeleri sayar (tarayıcı testleri aynı sunucuyu paylaşır): en az bu ikisi.
    count = re.search(r"deneme sayısı \((\d+)\)", app.page.inner_text("#gecmis-karsilastirma"))
    assert count and int(count.group(1)) >= 2
    app.page.click("#karsilastirma-kapat")
    assert app.page.is_hidden("#gecmis-karsilastirma")
    assert app.problems == []


def test_open_code_and_delete(app):
    app.open()
    clear_history(app)
    run_test(app, SECOND)
    app.page.fill("#strateji-kodu", "# başka bir şey")
    open_history(app, 1)
    app.page.click(f'{ROWS} button[data-islem="ac"]')
    app.page.wait_for_selector("#gecmis", state="hidden")
    assert app.page.input_value("#strateji-kodu") == SECOND  # kayıttaki kod editöre geldi, grafiğe dönüldü

    open_history(app, 1)
    delete = f'{ROWS} button[data-islem="sil"]'
    app.page.click(delete)
    assert app.page.inner_text(delete) == "Emin misin?" and app.page.locator(ROWS).count() == 1
    app.page.click(delete)
    app.page.wait_for_function("() => document.getElementById('gecmis-tablosu').innerText.includes('Henüz kayıt yok')")
    app.page.go_back()  # geri tuşu grafiğe döner (G-106)
    app.page.wait_for_selector("#gecmis", state="hidden")
    assert app.problems == []
