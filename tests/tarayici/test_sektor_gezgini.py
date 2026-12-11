"""G-380: Sektör gezgini (Piyasa bakışı → Sektör gezgini). Gerçek sembol listesiyle: ülke → endeks → sektör → şirket."""


def rows(app):
    return app.page.eval_on_selector_all("#gezgin-tablosu tbody tr[data-sembol]", "rs => rs.map(r => r.dataset.sembol)")


def test_country_index_sector_company_and_open_chart(app):
    app.open()
    app.open_market("gezgin")
    app.page.wait_for_selector("#gezgin", state="visible")
    assert app.page.is_hidden("#grafik")
    app.page.wait_for_selector('#gezgin-ulkeler [data-ulke="tr"][aria-selected="true"]')
    assert app.page.inner_text("#gezgin-ozet") == "Türkiye · 100 şirket"
    assert len(rows(app)) == 100

    # BIST 30, BIST 100'ün alt endeksi: hemen altında, içeride.
    order = app.page.eval_on_selector_all("#gezgin-endeksler [data-endeks]", "rs => rs.map(r => r.dataset.endeks)")
    assert order[:3] == ["", "BIST100", "BIST30"]
    assert "alt-1" in app.page.get_attribute('#gezgin-endeksler [data-endeks="BIST30"]', "class")

    app.page.click('#gezgin-endeksler [data-endeks="BIST30"]')
    assert len(rows(app)) == 30
    banks = app.page.locator('#gezgin-sektorler [data-sektor="Banka"]')
    count = int(banks.locator(".sayi").inner_text())
    assert 0 < count < 8  # BIST 100'de 8 banka; BIST 30'da daha az
    assert banks.locator('.gezgin-grafik[data-sembol="XBANK.IS"]').count() == 1  # sektör endeksi grafiği
    banks.click()
    assert len(rows(app)) == count
    assert app.page.inner_text("#gezgin-ozet") == f"Türkiye · BIST 30 · Banka · {count} şirket"

    # Ülke değişince endeks ve sektör sıfırlanır; ABD'de NASDAQ ve NYSE birlikte, S&P 500 sadece grafik.
    app.page.click('#gezgin-ulkeler [data-ulke="us"]')
    assert app.page.inner_text("#gezgin-ozet").startswith("ABD · ")
    assert "sadece-grafik" in app.page.get_attribute('#gezgin-endeksler [data-endeks="^GSPC"]', "class")
    app.page.fill("#gezgin-ara", "micro")
    assert "MSFT" in rows(app)

    # Seçim saklanır; satır grafiği açar.
    saved = app.page.evaluate("() => JSON.parse(localStorage.getItem('vela.gezgin'))")
    assert saved == {"country": "us", "index": "", "sector": ""}
    app.page.click('#gezgin-tablosu tr[data-sembol="MSFT"]')
    app.page.wait_for_selector("#gezgin", state="hidden")
    app.wait_until_ready()
    assert "MSFT" in app.page.evaluate("() => location.hash")
    assert app.problems == []


def test_index_chart_button_opens_index(app):
    app.open()
    app.open_market("gezgin")
    app.page.click('#gezgin-ulkeler [data-ulke="tr"]')
    app.page.click('#gezgin-endeksler [data-endeks="BIST100"] .gezgin-grafik')
    app.page.wait_for_selector("#gezgin", state="hidden")
    app.wait_until_ready()
    assert "XU100" in app.page.evaluate("() => location.hash")
    assert app.problems == []
