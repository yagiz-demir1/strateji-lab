"""Piyasa rejimi (07.12): grafikte yükseliş / düşüş / yatay şeritleri, düğmeyle gizlenir; strateji sonucunda tablo.

Sahte veri 2023-01-02 … 2026-11-27 (rastgele yürüyüş): ilk ~219 gün rejimsiz, sonrası en az bir bölge.
"""

from test_strateji_paneli import run_test

COUNT = "() => Number(document.querySelector('#rejim-katmani')?.dataset.bolgeSayisi || 0)"


def test_regime_bands_are_off_by_default_and_toggle_on(app):
    # 08.12 (Yağız): şeritler varsayılan kapalı; düğmeyle açılır, seçim saklanır.
    app.open("#AAPL/1w")  # haftalık: bütün veri görünür
    app._wait(f"() => ({COUNT})() > 0", None, 10_000, "rejim bölgeleri beklenirken")
    bands = app.page.locator("#rejim-katmani .rejim-bolge")
    legend = app.page.locator("#rejim-aciklama")
    assert bands.count() == 0 and not legend.is_visible()
    assert app.page.get_attribute("#rejim-bolgeleri", "aria-pressed") == "false"

    app.page.click("#rejim-bolgeleri")
    assert bands.count() > 0 and legend.is_visible()
    assert app.page.get_attribute("#rejim-bolgeleri", "aria-pressed") == "true"
    text = legend.inner_text()
    assert "Yükseliş" in text and "Düşüş" in text and "Yatay" in text and "Şimdi:" in text
    assert "200 günlük" in legend.get_attribute("title")

    app.page.reload()  # açık bırakılan seçim yeniden açılışta korunur
    app._wait(f"() => ({COUNT})() > 0", None, 10_000, "rejim bölgeleri beklenirken")
    assert bands.count() > 0

    app.page.click("#rejim-bolgeleri")
    assert bands.count() == 0 and not legend.is_visible()
    assert app.page.get_attribute("#rejim-bolgeleri", "aria-pressed") == "false"
    assert not app.problems, app.problems


def test_strategy_result_shows_returns_by_regime(app):
    app.open()
    run_test(app)
    app.page.click('[data-alt-sekme="sonuc"]')
    table = app.page.locator("#strateji-rejimler")
    assert table.is_visible()
    text = table.inner_text()
    assert "Piyasa rejimine göre strateji:" in app.page.inner_text("#strateji-notlar")
    for word in ("Piyasa rejimine göre", "Yükseliş", "Düşüş", "Yatay", "Strateji", "Al-tut", "Pozisyonda"):
        assert word in text
    assert table.locator("tbody tr").count() == 3
    assert app.problems == []
