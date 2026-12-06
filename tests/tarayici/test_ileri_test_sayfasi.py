"""İleri test günlüğü sayfası (06.12): strateji özeti, kayıt listesi, süzme, satırdan grafiğe geçiş."""

STRATEGIES = "#ileri-stratejiler tbody tr[data-strateji]"
ROWS = "#ileri-satirlar tbody tr[data-sembol]"


def test_forward_page_lists_strategies_and_filters(app):
    app.open()
    app.page.click("#sayfa-ileri")
    app.page.wait_for_selector("#ileri", state="visible")
    app.page.wait_for_selector(STRATEGIES)
    assert app.page.is_hidden("#grafik")
    assert "3 işlem günü" in app.page.inner_text("#ileri-ozet") and "4 kayıt" in app.page.inner_text("#ileri-ozet")
    assert app.page.locator(STRATEGIES).count() == 2 and app.page.locator(ROWS).count() == 4
    crossover = app.page.locator(f'{STRATEGIES}[data-strateji="ma_crossover"]')
    text = crossover.inner_text()
    # AAPL hep pozisyonda: +%21; THYAO ilk gün pozisyonda: −%1 → ortalama +%10
    assert "Ortalama kesişimi" in text and "+%10,0" in text and "1 / 2" in text
    assert crossover.locator("svg.kivilcim polyline").count() == 2  # strateji ve al-tut
    first = app.page.locator(ROWS).nth(0).inner_text()
    assert "AAPL" in first and "Uzun" in first and "+%21,0" in first  # en iyi üstte

    crossover.click()
    assert app.page.locator(ROWS).count() == 2
    assert "Ortalama kesişimi" in app.page.text_content("#ileri-liste-basligi")
    assert "Nakit" in app.page.locator(f'{ROWS}[data-sembol="THYAO.IS"]').inner_text()
    crossover.click()  # ikinci tıklama süzgeci kaldırır
    assert app.page.locator(ROWS).count() == 4

    app.page.click("#ileri-yenile")
    app.page.wait_for_function("() => document.getElementById('ileri-durum').dataset.durum === 'tamam'")
    app.page.locator(f'{ROWS}[data-sembol="AAPL"]').nth(0).click()
    app.page.wait_for_selector("#ileri", state="hidden")
    assert "AAPL" in app.page.evaluate("() => location.hash")
    assert app.problems == []
