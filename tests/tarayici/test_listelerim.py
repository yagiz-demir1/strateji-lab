"""G-084: Kullanıcı izleme listeleri tarayıcı testleri."""

import pytest

def test_custom_watchlist_lifecycle(app):
    app.open()
    
    # 1. Liste oluşturma
    app.page.click("#yeni-liste")
    assert app.page.is_visible("#yeni-liste-alani")
    app.page.fill("#yeni-liste-adi", "Bankalar")
    app.page.keyboard.press("Enter")
    
    # Liste seçildi mi?
    app.page.wait_for_selector("#liste-secimi button[aria-pressed=true]:has-text('Bankalar')")
    assert app.page.inner_text("#liste-secimi button[aria-pressed=true]") == "Bankalar"
    assert app.page.is_visible("#liste-yonetimi")
    
    # 2. Sembol ekleme (THYAO grafikteyken)
    app.page.click("#listeye-ekle")
    app.page.wait_for_selector("#sembol-listesi .kod:has-text('THYAO')")
    
    # 3. Sayfa yenilenince seçim duruyor mu?
    app.page.reload()
    app.wait_until_ready()
    app.page.wait_for_selector("#liste-secimi button[aria-pressed=true]:has-text('Bankalar')")
    assert app.page.inner_text("#liste-secimi button[aria-pressed=true]") == "Bankalar"
    assert app.page.locator("#sembol-listesi .kod").count() == 1
    
    # 4. Sembol çıkarma
    app.page.hover("#sembol-listesi li")
    app.page.click("button[data-cikar='THYAO.IS']")
    app.page.wait_for_selector("#sembol-listesi .kod", state="hidden")
    
    # 5. İki adımlı silme
    btn = app.page.locator("#listeyi-sil")
    btn.click()
    assert btn.inner_text() == "Emin misin?"
    btn.click()
    
    # Varsayılana döndü mu?
    app.page.wait_for_selector("#liste-secimi button[aria-pressed=true]:has-text('BIST 30')")
    assert app.page.inner_text("#liste-secimi button[aria-pressed=true]") == "BIST 30"

def test_builtin_lists_cannot_be_modified(app):
    app.open()
    # Hazır liste seçili
    app.page.wait_for_selector("#liste-secimi button[aria-pressed=true]:has-text('BIST 30')")
    assert app.page.is_hidden("#liste-yonetimi")
    assert app.page.locator(".satir-cikar").count() == 0
