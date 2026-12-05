"""G-101: Tarayıcı sayfası tarayıcı testleri (sahte veri: tests/tarayici/sunucu.py)."""


def open_scanner(app):
    app.open()
    app.page.click("#sayfa-tarayici")
    assert app.page.is_visible("#tarayici") and not app.page.is_visible("#grafik")
    app._wait("() => document.querySelectorAll('#tarama-evren option').length > 0", None, 10_000,
              "Evren listesi gelmedi")


def run_scan(app, condition, universe="Emtia"):
    app.page.fill("#tarama-kosulu", condition)
    app.page.select_option("#tarama-evren", universe)
    app.page.click("#tarama-baslat")
    app._wait("() => ['tamam', 'hata'].includes(document.getElementById('tarama-durum').dataset.durum)", None,
              60_000, "Tarama bitmedi")


def test_scan_lists_all_symbols_for_an_always_true_condition(app):
    open_scanner(app)
    run_scan(app, "close > 0")
    assert app.page.get_attribute("#tarama-durum", "data-durum") == "tamam"
    assert "koşulu son mumda sağlayan 9 / 9 sembol" in app.page.inner_text("#tarama-durum")
    assert app.page.locator("#tarama-sonuclari tbody tr").count() == 9
    header = app.page.inner_text("#tarama-sonuclari thead")
    for text in ("Sembol", "Kapanış", "Günlük değişim", "RSI 14"):
        assert text in header
    assert app.problems == []


def test_example_chip_fills_the_condition_and_enter_runs(app):
    open_scanner(app)
    app.page.click('#tarama-ornekleri button:has-text("200 günlük ortalamanın üstünde")')
    assert app.page.input_value("#tarama-kosulu") == "close > sma(close, 200)"
    app.page.select_option("#tarama-evren", "Emtia")
    app.page.press("#tarama-kosulu", "Enter")
    app._wait("() => document.getElementById('tarama-durum').dataset.durum === 'tamam'", None, 60_000,
              "Tarama bitmedi")
    assert "/ 9 sembol" in app.page.inner_text("#tarama-durum")
    assert app.problems == []


def test_bad_formula_shows_message(app):
    open_scanner(app)
    run_scan(app, "close + 1")
    assert app.page.get_attribute("#tarama-durum", "data-durum") == "hata"
    assert "mantıksal" in app.page.inner_text("#tarama-durum").lower()
    assert all("400" in problem for problem in app.problems), app.problems


def test_clicking_a_result_opens_its_chart(app):
    open_scanner(app)
    run_scan(app, "close > 0")
    app.page.click('#tarama-sonuclari tbody tr[data-sembol="GC=F"]')
    assert app.page.is_visible("#grafik") and not app.page.is_visible("#tarayici")
    app.wait_for_legend("GC=F")
    assert app.problems == []


def test_only_one_page_is_open_at_a_time(app):
    open_scanner(app)
    app.page.click("#sayfa-arastirma")
    assert app.page.is_visible("#arastirma") and not app.page.is_visible("#tarayici")
    assert app.page.get_attribute("#sayfa-tarayici", "aria-pressed") == "false"
    app.page.click("#sayfa-arastirma")  # açık sayfanın düğmesi grafiğe döndürür
    assert app.page.is_visible("#grafik") and not app.page.is_visible("#arastirma")
    assert app.problems == []
