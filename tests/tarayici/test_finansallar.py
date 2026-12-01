"""G-088: Finansallar sekmesi tarayıcı testleri."""
import pytest

def test_tab_switching_and_url(app):
    app.open()
    app.page.click('a#sekme-finansallar')
    app.page.wait_for_selector("section#finansallar", state="visible")
    assert app.page.evaluate("location.hash") == "#THYAO.IS/finansallar"
    assert not app.page.locator("section#section-grafik").is_visible()

    app.page.click('a#sekme-grafik')
    app.page.wait_for_selector("section#section-grafik", state="visible")
    assert "/1d" in app.page.evaluate("location.hash")
    assert not app.page.locator("section#finansallar").is_visible()

def test_financial_summary_cards(app):
    app.open("#THYAO.IS/finansallar")
    app.page.wait_for_selector(".kart")
    
    cards = app.page.locator(".kart")
    assert cards.count() == 7
    
    market_cap = app.page.locator(".kart", has_text="Piyasa değeri").locator(".deger").inner_text()
    assert "404 mr ₺" in market_cap
    
    pe = app.page.locator(".kart", has_text="F/K").locator(".deger").inner_text()
    assert "4,1" in pe

def test_period_and_table_toggles(app):
    app.open("#THYAO.IS/finansallar")
    app.page.wait_for_selector("#finansal-tablo")
    
    assert app.page.locator('button[data-donem="annual"]').get_attribute("aria-pressed") == "true"
    header_cells = app.page.locator("#finansal-tablo thead th")
    assert "2024" in header_cells.nth(1).inner_text()
    
    app.page.click('button[data-donem="quarterly"]')
    app.page.wait_for_function("() => document.querySelector('#finansal-tablo thead th:nth-child(2)').textContent.includes('Ç')")
    assert "Ç3" in header_cells.nth(1).inner_text()

    app.page.click('button[data-tablo="bilanco"]')
    app.page.wait_for_selector('tr[data-kalem="total_assets"]')
    assert "Toplam Varlıklar" in app.page.locator("#finansal-tablo tbody tr").nth(0).inner_text()

def test_non_stock_shows_message(app):
    app.open("#XU100.IS/finansallar")
    app.page.wait_for_selector("#finansal-mesaj")
    # API'den (get_financials) gelen mesaj veya hardcoded endeks mesajı
    msg = app.page.locator("#finansal-mesaj").inner_text()
    assert "finansal tablo" in msg
