"""G-090, G-091: Finansallar sekmesinin tarayıcı testleri (sahte veriyle)."""

import re


def test_financials_tab_switching_and_address(app):
    app.open()
    # Sekmeye tıkla
    app.page.click("#sekme-finansallar")
    assert app.page.evaluate("location.hash") == "#THYAO.IS/finansallar"
    # Görünürlük kontrolü
    assert app.page.locator("#finansallar").is_visible()
    assert not app.page.locator(".grafik-alani").is_visible()
    # Sekme stili
    classes = app.page.locator("#sekme-finansallar").get_attribute("class") or ""
    assert "secili" in classes
    assert app.page.locator("#sekme-finansallar").get_attribute("aria-current") == "page"
    # Grafiğe dönüş
    app.page.click("#sekme-grafik")
    assert app.page.evaluate("location.hash") == "#THYAO.IS/1d"
    assert app.page.locator(".grafik-alani").is_visible()
    assert not app.page.locator("#finansallar").is_visible()
    assert app.problems == []


def test_direct_financials_link_and_header(app):
    # Doğrudan finansallar linki
    app.open("#THYAO.IS/finansallar")
    # Grafik verisi de yüklenmeli (sayfa hazır olana kadar bekle)
    app.wait_until_ready()
    # Başlığın güncellenmesini bekle (3 parça olana kadar: Ad · Sembol · Kur)
    app.page.wait_for_function("() => document.getElementById('finansal-baslik').innerText.split(' · ').length === 3")
    assert app.page.locator("#finansallar").is_visible()
    # Başlık
    header = app.page.locator("#finansal-baslik").inner_text()
    assert "Türk Hava Yolları" in header
    assert "THYAO.IS" in header
    assert "TRY" in header
    assert app.problems == []


def test_financials_unavailable_message(app):
    # Endeksler için finansal veri uygun değil (XU100.IS hisse değil)
    app.open("#XU100.IS/finansallar")
    app.wait_until_ready()
    # Mesajın gelmesini bekle (Yükleniyor... metninden kurtulana kadar)
    app.page.wait_for_function("() => { const t = document.getElementById('finansal-mesaj').innerText; return t && t !== 'Yükleniyor…'; }")
    mesaj = app.page.locator("#finansal-mesaj").inner_text()
    assert "finansal tablo yok" in mesaj
    assert app.problems == []


def test_financials_error_message(app):
    # SNDK veri hatası veriyor
    app.open("#SNDK/finansallar")
    app.wait_until_ready()
    # Mesajın gelmesini bekle
    app.page.wait_for_function("() => { const t = document.getElementById('finansal-mesaj').innerText; return t && t !== 'Yükleniyor…'; }")
    mesaj = app.page.locator("#finansal-mesaj").inner_text()
    assert "alınamadı" in mesaj
    assert "SNDK" in mesaj
    # 502 hatası beklendiği için app.problems kontrol edilmez (sunucu.py hatası)


def test_symbol_switch_updates_financials(app):
    app.open("#THYAO.IS/finansallar")
    app.wait_until_ready()
    # Liste yüklendi mi?
    app.page.wait_for_selector("#sembol-listesi li")
    # Listedeki başka bir sembole tıkla (BIMAS.IS)
    bimas = app.page.locator("#sembol-listesi button[title*='BIMAS.IS']")
    bimas.click()
    # Başlık değişmeli
    app.page.wait_for_function("(b) => document.getElementById('finansal-baslik').innerText.includes('BIMAS')")
    assert app.page.evaluate("location.hash") == "#BIMAS.IS/finansallar"
    assert "Birleşik Mağazalar" in app.page.locator("#finansal-baslik").inner_text()
    assert app.problems == []


def test_financial_summary_cards_and_period_buttons(app):
    app.open("#THYAO.IS/finansallar")
    app.wait_until_ready()

    app.page.wait_for_selector("#finansal-ozet .kart")
    kartlar = app.page.locator("#finansal-ozet .kart")
    assert kartlar.count() == 7

    beklenen_kartlar = [
        ("Piyasa değeri", "404 mr ₺"),
        ("F/K", "4,1"),
        ("PD/DD", "0,82"),
        ("Temettü verimi", "–"),
        ("Net kâr marjı", "%32,9"),
        ("Özsermaye kârlılığı", "%46,3"),
        ("Borç/özsermaye", "0,67"),
    ]

    for i, (beklenen_etiket, beklenen_deger) in enumerate(beklenen_kartlar):
        kart = kartlar.nth(i)
        assert kart.locator(".etiket").inner_text() == beklenen_etiket
        assert kart.locator(".deger").inner_text() == beklenen_deger

    annual_btn = app.page.locator("button[data-donem='annual']")
    quarterly_btn = app.page.locator("button[data-donem='quarterly']")

    assert annual_btn.get_attribute("aria-pressed") == "true"
    assert quarterly_btn.get_attribute("aria-pressed") == "false"

    quarterly_btn.click()
    app.page.wait_for_function("() => document.querySelector(\"button[data-donem='quarterly']\").getAttribute('aria-pressed') === 'true'")
    assert annual_btn.get_attribute("aria-pressed") == "false"

    app.page.wait_for_function(
        "() => { const kartlar = Array.from(document.querySelectorAll('#finansal-ozet .kart')); "
        "const km = kartlar.find(k => k.querySelector('.etiket')?.textContent.includes('Net kâr')); "
        "return km?.querySelector('.deger')?.textContent === '–'; }"
    )

    assert app.problems == []


def test_no_summary_cards_or_period_buttons_for_index(app):
    # Ayrı sayfa: aynı sayfada sadece adresin # kısmını değiştirmek sayfayı yeniden yüklemez.
    app.open("#XU100.IS/finansallar")
    app.wait_until_ready()
    app.page.wait_for_function("() => { const t = document.getElementById('finansal-mesaj').innerText; return t && t !== 'Yükleniyor…'; }")
    assert not app.page.locator("#finansal-ozet").is_visible()
    assert not app.page.locator("button[data-donem='annual']").is_visible()
    assert app.problems == []
