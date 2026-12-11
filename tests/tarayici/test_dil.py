"""G-160: Ayarlar → Dil'den English seçilince arayüz İngilizce görünür; seçim saklanır (Yağız 11.12).

Metinler kodda Türkçe kalır; `js/i18n.js` sayfadaki yazıları `static/i18n/en.json` sözlüğüyle değiştirir.
Şirket adları ve kullanıcının yazdığı kod çevrilmez.
"""

LANGUAGE_KEY = "vela.dil"
TURKISH_LETTERS = "çğıöşüÇĞİÖŞÜ"

# Görünen metinlerde ve ipuçlarında Türkçe harf geçen yazılar (çevirinin dışında bırakılanlar hariç).
LEFTOVER_SCRIPT = """(letters) => {
  const turkish = (text) => [...text].some((c) => letters.includes(c));
  const out = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const element = node.parentElement;
    if (!element || element.closest('[translate="no"], script, style, textarea, code')) continue;
    if (!element.checkVisibility()) continue;
    if (turkish(node.data)) out.add(node.data.trim());
  }
  for (const element of document.body.querySelectorAll('[title], [placeholder], [aria-label]')) {
    if (element.closest('[translate="no"]')) continue;
    for (const name of ['title', 'placeholder', 'aria-label']) {
      const value = element.getAttribute(name);
      if (value && turkish(value)) out.add(value);
    }
  }
  return [...out];
}"""


def open_in(app, language: str) -> None:
    """Sayfayı seçili dille açar ve grafik bilgisi gelene kadar bekler."""
    app.page.goto(app.base_url)
    app.page.evaluate("([key, value]) => localStorage.setItem(key, value)", [LANGUAGE_KEY, language])
    app.page.goto(app.base_url)
    wait_for_chart(app, "Volume" if language == "en" else "Hacim")


def wait_for_chart(app, word: str) -> None:
    app.page.wait_for_function("(word) => document.getElementById('mum-bilgisi').textContent.includes(word)", arg=word)


def open_language_section(app) -> None:
    app.page.click("#ayarlar")
    app.page.click("#ayarlar-liste .ayar-oge[data-bolum='dil']")
    app.page.wait_for_selector(".ayar-icerik[data-bolum='dil']", state="visible")


def company_names(app) -> list[str]:
    return app.page.evaluate("() => fetch('/api/symbols').then((r) => r.json()).then((rows) => rows.map((r) => r.name))")


def test_turkish_is_default_and_english_is_selectable(app):
    app.open()
    assert app.page.evaluate("() => document.documentElement.lang") == "tr"
    assert app.page.inner_text("#sekme-grafik") == "Grafik"
    open_language_section(app)
    assert app.page.input_value("#ayarlar-dil") == "tr"
    options = app.page.eval_on_selector_all("#ayarlar-dil option", "os => os.map(o => [o.value, o.text, o.disabled])")
    assert options == [["tr", "Türkçe", False], ["en", "English", False]]
    assert app.problems == []


def test_choosing_english_translates_the_page_and_is_remembered(app):
    app.open()
    open_language_section(app)
    with app.page.expect_navigation():
        app.page.select_option("#ayarlar-dil", "en")  # sayfa yeniden yüklenir
    wait_for_chart(app, "Volume")
    assert app.page.evaluate("() => document.documentElement.lang") == "en"
    assert app.page.inner_text("#sekme-grafik") == "Chart"
    assert app.page.inner_text("#gostergeler") == "ƒx Indicators"
    assert app.page.get_attribute("#sembol-ara", "placeholder") == "Search symbol"
    app.page.click("#ayarlar")
    assert app.page.inner_text("#ayarlar-baslik") == "Settings"
    rows = app.page.eval_on_selector_all("#ayarlar-liste .ayar-oge:not([hidden]) .ayar-ad", "es => es.map(e => e.innerText)")
    assert rows == ["Theme", "Language", "Time", "Data", "Error log", "About", "Guide"]  # G-185, G-201
    assert rows == ["Theme", "Language", "Time", "Data", "Backup", "Error log", "About"]  # G-185, G-186
    assert app.page.inner_text("#ayarlar-deger-dil") == "English"
    assert app.page.inner_text("#ayarlar-deger-tema") == "Dark"
    # Yeniden açılınca da İngilizce
    app.page.reload()
    wait_for_chart(app, "Volume")
    assert app.page.inner_text("#sekme-grafik") == "Chart"
    # Türkçeye dönüş
    open_language_section(app)
    with app.page.expect_navigation():
        app.page.select_option("#ayarlar-dil", "tr")
    wait_for_chart(app, "Hacim")
    assert app.page.inner_text("#sekme-grafik") == "Grafik"
    assert app.page.evaluate("(key) => localStorage.getItem(key)", LANGUAGE_KEY) == "tr"
    assert app.problems == []


def test_english_main_screen_shows_no_turkish_text(app):
    open_in(app, "en")
    leftovers = app.page.evaluate(LEFTOVER_SCRIPT, TURKISH_LETTERS)
    names = company_names(app)
    for name in sorted(names, key=len, reverse=True):  # şirket adları özel addır, çevrilmez
        leftovers = [text.replace(name, "") for text in leftovers]
    leftovers = [text for text in leftovers if any(c in TURKISH_LETTERS for c in text)]
    assert leftovers == []
    # Mum bilgisi: açılış, yüksek, düşük, kapanış → O H L C
    labels = app.page.eval_on_selector_all("#mum-bilgisi .etiket", "es => es.map(e => e.innerText)")
    assert labels == ["O", "H", "L", "C"]
    assert app.problems == []


def test_text_written_later_is_translated(app):
    open_in(app, "en")
    # Sonradan yazılan metin (ör. sunucudan gelen hata) ve değişkenli metin de çevrilir
    app.page.evaluate("() => { document.getElementById('durum').textContent = 'Bu sembol için veri yok.'; }")
    app.page.wait_for_function("() => document.getElementById('durum').textContent === 'No data for this symbol.'")
    app.page.evaluate("() => { document.getElementById('durum').textContent = 'Sembol bulunamadı: XYZ'; }")
    app.page.wait_for_function("() => document.getElementById('durum').textContent === 'Symbol not found: XYZ'")
    # Sözlükte olmayan metin olduğu gibi kalır
    app.page.evaluate("() => { document.getElementById('durum').textContent = 'Sözlükte olmayan cümle'; }")
    app.page.wait_for_timeout(200)
    assert app.page.inner_text("#durum") == "Sözlükte olmayan cümle"
    assert app.problems == []


def test_theme_light_is_translated_by_context(app):
    # "Açık" tema seçeneğinde Light'tır (başka yerlerde başka anlamda kullanılır)
    open_in(app, "en")
    app.page.click("#ayarlar")
    app.page.click("#ayarlar-liste .ayar-oge[data-bolum='tema']")
    options = app.page.eval_on_selector_all("#ayarlar-tema option", "os => os.map(o => o.text)")
    assert options == ["Dark", "Light", "Same as system"]
    assert app.problems == []


# --- G-160b: strateji paneli ve atölye ---------------------------------------------------------------------------------


def user_names(app) -> list[str]:
    """Kullanıcının verdiği adlar (sonuç geçmişindeki strateji adları): veridir, çevrilmez."""
    return app.page.evaluate("() => fetch('/api/history').then((r) => r.json()).then((rows) => rows.map((r) => r.strategy))")


def turkish_leftovers(app) -> list[str]:
    """Görünen Türkçe harfli yazılar; şirket adları ve kullanıcının verdiği adlar çıkarılır (özel addır, çevrilmez)."""
    leftovers = app.page.evaluate(LEFTOVER_SCRIPT, TURKISH_LETTERS)
    for name in sorted(set(company_names(app)) | set(user_names(app)), key=len, reverse=True):
        leftovers = [text.replace(name, "") for text in leftovers]
    return [text for text in leftovers if any(c in TURKISH_LETTERS for c in text)]


def run_strategy_test(app) -> None:
    app.page.click("#strateji-test-et")
    app.page.wait_for_selector("#strateji-ozet .kart", timeout=60_000)


def test_english_strategy_result_shows_no_turkish_text(app):
    open_in(app, "en")
    run_strategy_test(app)
    assert turkish_leftovers(app) == []
    labels = app.page.eval_on_selector_all("#strateji-ozet .kart .etiket", "es => es.map(e => e.innerText)")
    assert labels[:2] == ["Total return", "Buy & hold"]
    app.strategy_tab("sonuc")
    assert turkish_leftovers(app) == []
    assert app.problems == []


def test_english_sweep_and_mix_show_no_turkish_text(app):
    open_in(app, "en")
    app.strategy_tab("param")
    app.page.fill("#param-izgara", "hizli=10,20; yavas=50,60")
    app.page.click("#param-tara")
    app.page.wait_for_selector("#param-ozet .kart", timeout=90_000)
    assert turkish_leftovers(app) == []
    app.strategy_tab("portfoy")
    app.page.click("#portfoy-test-et")
    app.page.wait_for_selector("#portfoy-ozet .kart", timeout=90_000)
    assert turkish_leftovers(app) == []
    for name in ("kayitli", "alarm", "bugun", "toplu"):
        app.strategy_tab(name)
        assert turkish_leftovers(app) == [], name
    assert app.problems == []


def test_english_indicator_menu_and_ready_strategies_are_translated(app):
    open_in(app, "en")
    app.page.click("#gostergeler")
    assert turkish_leftovers(app) == []
    assert app.page.locator("#gosterge-menusu", has_text="Simple Moving Average").count() == 1
    app.page.keyboard.press("Escape")
    app.page.click("#hazir-stratejiler")
    assert turkish_leftovers(app) == []
    assert app.problems == []


def test_english_workshop_pages_show_no_turkish_text(app):
    open_in(app, "en")
    run_strategy_test(app)
    for name in ("gecmis", "ileri", "arastirma"):
        app.open_workshop(name)
        app.page.wait_for_timeout(500)
        assert turkish_leftovers(app) == [], name
    assert app.page.inner_text("#sayfa-gecmis") == "Result history"
    assert app.problems == []


def test_english_template_menu_and_form(app):
    """G-200: hazır strateji menüsü ve parametre formu İngilizce."""
    open_in(app, "en")
    app.page.click("#hazir-stratejiler")
    app.page.wait_for_selector('#hazir-menusu [data-hazir="donchian-kirilimi"]')
    groups = app.page.locator("#hazir-menusu .menu-grup-basligi").all_text_contents()
    assert groups == ["Trend following", "Mean reversion", "Momentum", "Breakout"]
    app.page.click('#hazir-menusu [data-hazir="donchian-kirilimi"]')
    app.page.wait_for_function("() => document.getElementById('sablon-basligi').textContent === 'Donchian breakout (20/10)'")
    assert app.page.inner_text("#sablon-test-et") == "▶ Apply and test"
    assert app.page.inner_text("#sablon-zayif").startswith("Weak spot:")
    leftovers = [t for t in app.page.locator("#sablon-formu label").all_inner_texts() if any(c in TURKISH_LETTERS for c in t)]
    assert leftovers == []
    assert app.problems == []


def test_english_first_run_guide(fresh_app):
    """G-201: ilk açılış rehberi İngilizce."""
    app = fresh_app
    app.page.add_init_script(f"localStorage.setItem('{LANGUAGE_KEY}', 'en')")
    app.open()
    app.page.wait_for_selector("#rehber", state="visible")
    app.page.wait_for_function("() => document.getElementById('rehber-baslik').textContent === 'Welcome to Vela'")
    assert "not investment advice" in app.page.inner_text("#rehber-metin")
    assert app.page.inner_text("#rehber-gec") == "Skip"
    for title in ("Data: pick a symbol", "First strategy", "First test"):
        app.page.click("#rehber-ileri")
        app.page.wait_for_function(f"() => document.getElementById('rehber-baslik').textContent === '{title}'")
        assert not any(c in TURKISH_LETTERS for c in app.page.inner_text("#rehber"))
    assert app.page.inner_text("#rehber-ileri") == "Finish"
    assert app.problems == []
