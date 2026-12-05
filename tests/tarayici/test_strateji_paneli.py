"""G-095: Strateji testi paneli tarayıcı testleri.

Sahte sunucunun verisi 2023-01-02 … 2026-11-27; testlerde final sınırı kayan 2 yıl (conftest), yani geliştirme
dönemi 2023-01 … 2024-11. Kod gerçekten ayrı süreçte çalışır (G-093), bu yüzden beklemeler uzun.
"""

LOOKAHEAD_CODE = '''@strateji(ad="Yarını bilen")
def yarin(f, g, p):
    yarin = f.close.shift(-1)
    return yarin > f.close, yarin < f.close
'''

RESULT_TIMEOUT = 60_000


def run_test(app):
    """Test et'e basar ve sonuç ya da hata gelene kadar bekler."""
    app.page.click("#strateji-test-et")
    app._wait("() => document.getElementById('strateji-test-et').disabled === false"
              " && document.getElementById('strateji-durum').dataset.durum !== 'calisiyor'",
              None, RESULT_TIMEOUT, "Strateji testi bitmedi")


def only_strategy_request_failed(problems):
    """Hatalı kodun 400 cevabı (ve tarayıcının bunun için yazdığı konsol satırı) dışında sorun yok."""
    return all("400" in problem for problem in problems)


def test_example_strategy_runs_and_shows_summary_results_and_trades(app):
    app.open()
    code = app.page.input_value("#strateji-kodu")
    assert "@strateji" in code and "def " in code  # örnek stratejiyle açılır

    run_test(app)
    summary = app.page.inner_text("#strateji-ozet")
    assert "geliştirme" in summary.lower() and "THYAO.IS" in summary
    for card in ("Toplam getiri", "Al-tut", "Sharpe", "En büyük düşüş", "İşlem"):
        assert card in summary
    notes = app.page.inner_text("#strateji-notlar")
    assert "Sharpe farkı" in notes and "deneme" in notes

    app.page.click('[data-alt-sekme="sonuc"]')
    assert app.page.is_visible("#alt-sonuc")
    table = app.page.inner_text("#strateji-metrikler")
    for text in ("Strateji", "Al-tut", "Yıllık getiri", "Yıllık oynaklık", "İsabet oranı"):
        assert text in table
    app.page.wait_for_selector("#sermaye-grafigi canvas")

    app.page.click('[data-alt-sekme="islemler"]')
    assert app.page.is_visible("#alt-islemler")
    assert app.page.locator("#islem-tablosu tbody tr").count() >= 1
    assert "Giriş" in app.page.inner_text("#islem-tablosu thead")
    assert app.problems == []


def test_syntax_error_is_shown_in_the_panel(app):
    app.open()
    app.page.fill("#strateji-kodu", "@strateji(ad='Bozuk')\ndef bozuk(f, g, p:\n    return 1\n")
    run_test(app)
    assert "satır" in app.page.inner_text("#strateji-durum")
    assert app.page.get_attribute("#strateji-durum", "data-durum") == "hata"
    assert only_strategy_request_failed(app.problems), app.problems


def test_lookahead_is_warned(app):
    app.open()
    app.page.fill("#strateji-kodu", LOOKAHEAD_CODE)
    run_test(app)
    assert "geleceğe bak" in app.page.inner_text("#strateji-notlar").lower()
    assert app.problems == []


def test_final_period_warns_before_and_reports_after(app):
    app.open()
    assert not app.page.is_visible("#final-uyarisi")
    app.page.select_option("#strateji-donem", "final")
    assert app.page.is_visible("#final-uyarisi") and "Final" in app.page.inner_text("#final-uyarisi")
    run_test(app)
    assert "final" in app.page.inner_text("#strateji-ozet").lower()
    assert app.problems == []


def test_tab_inserts_spaces_and_code_is_kept_after_reload(app):
    app.open()
    app.page.click("#strateji-kodu")
    app.page.keyboard.press("Control+A")
    app.page.keyboard.type("# kendi stratejim")
    app.page.keyboard.press("Tab")
    assert app.page.input_value("#strateji-kodu") == "# kendi stratejim    "
    assert app.page.evaluate("document.activeElement.id") == "strateji-kodu"  # odak alanda kaldı

    app.open()
    assert app.page.input_value("#strateji-kodu") == "# kendi stratejim    "
    assert app.problems == []
