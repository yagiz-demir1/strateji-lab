"""Kendi göstergesi (06.12): menüden editör açılır, kod denenir, kaydedilir, grafiğe eklenir, ayarlanır, silinir."""

KANAL = '''@gosterge(ad="Kanal", parametreler={"n": 10}, panel="fiyat")
def kanal(f, g, p):
    orta = f.close.rolling(p.n).mean()
    return {"ust": orta * 1.02, "alt": orta * 0.98}
'''
LEGEND = "#gosterge-listesi .gosterge-satiri"


def clear_custom(app):
    app.page.evaluate("""async () => {
      localStorage.removeItem('vela.gostergeler');
      for (const item of await (await fetch('/api/custom-indicators')).json())
        await fetch(`/api/custom-indicators/${item.file}`, { method: 'DELETE' });
    }""")


def open_editor(app):
    app.page.click("#gostergeler")
    app.page.click("#gosterge-yaz")
    app.page.wait_for_selector("#gosterge-editoru", state="visible")


def status_is(app, kind):
    app.page.wait_for_function("(k) => document.getElementById('gosterge-editor-durum').dataset.durum === k",
                               arg=kind, timeout=30_000)
    return app.page.inner_text("#gosterge-editor-durum")


def test_write_try_save_and_draw(app):
    app.open()
    clear_custom(app)
    app.open()
    open_editor(app)
    assert "@gosterge" in app.page.input_value("#gosterge-kodu")  # örnek kod hazır
    app.page.click("#gosterge-editor-dene")
    text = status_is(app, "tamam")
    assert "Yumuşak RSI" in text and "alt panelde" in text and "deger =" in text

    app.page.fill("#gosterge-kodu", "import os\n" + KANAL)
    app.page.click("#gosterge-editor-dene")
    assert "İzin verilmeyen" in status_is(app, "hata")

    app.page.fill("#gosterge-kodu", KANAL)
    app.page.click("#gosterge-editor-kaydet")
    assert "Kaydedildi" in status_is(app, "tamam")
    app.page.click("#gosterge-editor-kapat")
    app.page.wait_for_function("(sel) => [...document.querySelectorAll(sel)].some(r => r.innerText.includes('Kanal'))",
                               arg=LEGEND, timeout=30_000)
    app.page.wait_for_function("""() => [...document.querySelectorAll('#gosterge-listesi .gosterge-satiri')]
      .some(r => r.innerText.includes('Kanal') && /\\d/.test(r.querySelector('.degerler').innerText))""",
                               timeout=30_000)
    assert app.page.get_attribute("#grafik", "data-bolme-sayisi") == "1"  # fiyatın üstünde: yeni bölme yok

    # Menüde ★ ile durur; ayar penceresinde parametresi değişir.
    app.page.click("#gostergeler")
    assert app.page.is_visible('#gosterge-menusu [data-gosterge="ozel:kanal"]')
    app.page.click("#gostergeler")
    app.page.click(f'{LEGEND} [data-ayar="ozel:kanal"]')
    app.page.fill('#gosterge-ayar-parametreler input[data-param="n"]', "20")
    app.page.click("#gosterge-ayar-tamam")
    app.page.wait_for_function("(sel) => [...document.querySelectorAll(sel)].some(r => r.innerText.includes('20'))",
                               arg=LEGEND)

    # Sayfa yenilenince gösterge geri gelir; silinince grafikten de kalkar.
    app.open()
    app.page.wait_for_function("(sel) => [...document.querySelectorAll(sel)].some(r => r.innerText.includes('Kanal'))",
                               arg=LEGEND, timeout=30_000)
    open_editor(app)
    app.page.select_option("#gosterge-editor-kayitli", "kanal")
    app.page.wait_for_function("() => document.getElementById('gosterge-kodu').value.includes('Kanal')")
    app.page.click("#gosterge-editor-sil")
    app.page.click("#gosterge-editor-sil")
    assert "Silindi" in status_is(app, "tamam")
    app.page.click("#gosterge-editor-kapat")
    app.page.wait_for_function("(sel) => ![...document.querySelectorAll(sel)].some(r => r.innerText.includes('Kanal'))",
                               arg=LEGEND)
    assert [p for p in app.problems if "400" not in p] == []
