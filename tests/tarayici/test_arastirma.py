"""G-099: Yapay zeka araştırması sayfası tarayıcı testleri (sahte model: tests/tarayici/sunucu.py).

Sahte veride (2023-01 … 2026-11) final sınırı kayan 2 yıl; geliştirme dönemi ~2 yıl, kayan pencere (3/1 yıl) için
kısa. Kod gerçekten ayrı süreçte çalışır.
"""

RESEARCH_TIMEOUT = 90_000


def open_research(app):
    app.open()
    app.page.click("#sayfa-arastirma")
    assert app.page.is_visible("#arastirma") and not app.page.is_visible("#grafik")
    app._wait("() => document.querySelectorAll('#arastirma-evren option').length > 0", None, 10_000,
              "Evren listesi gelmedi")


def run_research(app, request="Emtialarda trend takip eden stratejiler bul", budget=3):
    app.page.fill("#arastirma-istegi", request)
    app.page.click("#arastirma-ayarlar-dugmesi")
    app.page.select_option("#arastirma-evren", "Emtia")
    app.page.fill("#arastirma-butce", str(budget))
    app.page.click("#arastirma-baslat")
    app._wait("() => ['bitti', 'hata', 'durduruldu'].includes(document.getElementById('arastirma-durum').dataset.durum)",
              None, RESEARCH_TIMEOUT, "Araştırma bitmedi")
    assert app.page.get_attribute("#arastirma-durum", "data-durum") == "bitti", app.page.inner_text("#arastirma-durum")


def select_row(app, name):
    app.page.click(f'#aday-tablosu tbody tr:has-text("{name}")')
    app._wait("(n) => document.getElementById('aday-detay').innerText.includes(n)", name, 5_000, f"{name} seçilmedi")


def test_research_runs_and_shows_candidates_and_details(app):
    open_research(app)
    options = app.page.locator("#arastirma-evren option").all_inner_texts()
    assert any("BIST30" in option for option in options) and any("Emtia" in option for option in options)
    run_research(app)

    status = app.page.inner_text("#arastirma-durum")
    assert "3 / 3 deneme" in status and "geliştirme" in status and "sahte model" in status
    rows = app.page.locator("#aday-tablosu tbody tr")
    assert rows.count() == 3
    header = app.page.inner_text("#aday-tablosu thead")
    for text in ("Aday strateji", "Sharpe", "Al-tut'a fark", "Kayan pencere", "Deflated Sharpe", "Karar"):
        assert text in header

    select_row(app, "Ortalama üstü")
    detail = app.page.inner_text("#aday-detay")
    assert "@strateji" in app.page.inner_text("#aday-kodu")
    for text in ("Geleceğe bakma testi geçti", "Kayan pencere", "Deflated Sharpe", "deneme", "Final dönem"):
        assert text in detail, text
    app.page.wait_for_selector("#aday-grafigi canvas")
    assert app.problems == []


def test_lookahead_candidate_cannot_go_to_final(app):
    open_research(app)
    run_research(app)
    assert "Geleceğe bakıyor" in app.page.inner_text('#aday-tablosu tbody tr:has-text("Yarını bilen")')
    select_row(app, "Yarını bilen")
    assert app.page.is_disabled("#final-test-et")
    assert "geleceğe bakıyor" in app.page.inner_text("#aday-detay").lower()
    assert app.problems == []


def test_final_test_needs_two_presses_and_runs_once(app):
    open_research(app)
    run_research(app)
    select_row(app, "RSI dönüşü")
    app.page.click("#final-test-et")
    assert app.page.get_attribute("#final-test-et", "data-onay") == "bekliyor"
    app.page.click("#final-test-et")
    app._wait("() => document.getElementById('aday-detay').innerText.includes('Final dönem (')", None, 60_000,
              "Final sonucu görünmedi")
    assert app.page.is_disabled("#final-test-et")
    assert app.problems == []


def test_open_in_workshop_puts_code_into_strategy_panel(app):
    open_research(app)
    run_research(app)
    select_row(app, "RSI dönüşü")
    app.page.click("#atolyede-ac")
    assert app.page.is_visible("#grafik") and not app.page.is_visible("#arastirma")
    assert 'ad="RSI dönüşü"' in app.page.input_value("#strateji-kodu")
    assert app.problems == []


def test_back_button_returns_to_chart(app):
    open_research(app)
    app.page.click("#arastirma-geri")
    assert app.page.is_visible("#grafik") and not app.page.is_visible("#arastirma")
    assert app.problems == []
