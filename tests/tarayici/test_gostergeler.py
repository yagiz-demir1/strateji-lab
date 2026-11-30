"""G-081: Göstergeler menüsü ve grafikte göstergeler tarayıcı testleri."""


def test_indicator_menu_interactions(app):
    app.open()
    # Menü aç-kapa
    app.page.click("#gostergeler")
    app.page.wait_for_selector("#gosterge-menusu", state="visible")
    assert app.page.is_visible("#gosterge-menusu")
    app.page.keyboard.press("Escape")
    app.page.wait_for_selector("#gosterge-menusu", state="hidden")
    assert not app.page.is_visible("#gosterge-menusu")

def test_add_panel_indicator_rsi(app):
    app.open()
    app.page.click("#gostergeler")
    app.page.click('button[data-gosterge="rsi"]')
    
    # RSI bir panel göstergesidir, bölme sayısı 2 olmalı
    app.page.wait_for_function("() => document.getElementById('grafik').dataset.bolmeSayisi === '2'")
    # Wait for parameters to appear in label
    app.page.wait_for_function("() => document.getElementById('gosterge-listesi').innerText.includes('(14)')")
    assert "(14)" in app.page.inner_text("#gosterge-listesi")
    
    # Silme
    app.page.click('button[data-kaldir="rsi"]')
    app.page.wait_for_function("() => document.getElementById('grafik').dataset.bolmeSayisi === '1'")
    assert "(14)" not in app.page.inner_text("#gosterge-listesi")
    assert app.problems == []

def test_add_price_indicator_sma(app):
    app.open()
    app.page.click("#gostergeler")
    app.page.click('button[data-gosterge="sma"]')
    
    # SMA bir fiyat göstergesidir, bölme sayısı değişmez
    app.page.wait_for_function("() => document.getElementById('gosterge-listesi').innerText.includes('(20)')")
    assert app.page.locator("#grafik").get_attribute("data-bolme-sayisi") == "1"
    assert app.problems == []

def test_indicator_persistence_and_max_panels(app):
    app.open()
    # 3 panel göstergesi ekle
    indicators = ["rsi", "macd", "atr", "stochastic"]
    for i in range(3):
        app.page.click("#gostergeler")
        app.page.click(f'button[data-gosterge="{indicators[i]}"]')
        app.page.wait_for_timeout(500)

    app.page.wait_for_function("() => document.getElementById('grafik').dataset.bolmeSayisi === '4'")
    
    # 4. panel göstergesini eklemeyi dene, hata mesajı gelmeli
    app.page.click("#gostergeler")
    app.page.click(f'button[data-gosterge="{indicators[3]}"]')
    app.page.wait_for_function("() => document.getElementById('durum').innerText.includes('En fazla 3 panel')")
    assert app.page.locator("#grafik").get_attribute("data-bolme-sayisi") == "4"

    # Sayfayı yenile, göstergeler durmalı
    app.page.reload()
    app.wait_until_ready()
    app.page.wait_for_function("() => document.getElementById('gosterge-listesi').innerText.includes('(14)')")
    assert "(14)" in app.page.inner_text("#gosterge-listesi")
    assert app.page.locator("#grafik").get_attribute("data-bolme-sayisi") == "4"
    assert app.problems == []


def test_indicators_are_redrawn_when_the_symbol_changes(app):
    """Sembol değişince seçili göstergeler yeni sembolün verisiyle yeniden çizilir (inceleme, 30.11)."""
    app.open()
    app.page.click("#gostergeler")
    app.page.click('button[data-gosterge="rsi"]')
    app.page.wait_for_function("() => document.getElementById('gosterge-listesi').innerText.includes('(14)')")
    first = app.page.inner_text("#gosterge-listesi")
    row = app.page.locator("#sembol-listesi button").nth(3)  # listeden başka bir sembol
    symbol = row.get_attribute("title").split(" · ")[0]
    row.click()
    app.wait_for_legend(symbol + " · ")
    app.page.wait_for_function(
        "(old) => { const t = document.getElementById('gosterge-listesi').innerText;"
        " return t.includes('(14)') && t !== old; }", arg=first)
    assert app.page.locator("#grafik").get_attribute("data-bolme-sayisi") == "2"
    assert app.problems == []
