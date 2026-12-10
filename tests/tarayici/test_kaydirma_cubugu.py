"""Kaydırma çubukları koyu temaya uyar (07.12): açık renkli sistem çubuğu yerine tema renkleri, her sayfada aynı."""

# Tema: tutamaç koyu gri, zemin saydam (arkasındaki koyu zemin görünür).
EXPECTED = "rgb(61, 61, 61) rgba(0, 0, 0, 0)"
COLOR = "(selector) => getComputedStyle(document.querySelector(selector)).scrollbarColor"


def test_scrollbars_use_theme_colors_on_every_page(app):
    app.open()
    # Ana ekran: sayfanın kendisi ve sembol listesi.
    for selector in ("html", ".sembol-listesi"):
        assert app.page.evaluate(COLOR, selector) == EXPECTED, selector
    # Tam sayfalar: kaydırılan kolon.
    # 10.12: alarmlar ayrı sayfa değil, grafiğin altındaki panelde bir sekme; önce o, sonra tam sayfa.
    for button, column in (("#sekme-alarm", "#alt-alarm .toplu-sol"), ("#sayfa-piyasa-bakisi", "#piyasa .aday-kolonu")):
        app.page.click(button)
        app.page.wait_for_selector(column, state="visible")
        assert app.page.evaluate(COLOR, column) == EXPECTED, column
