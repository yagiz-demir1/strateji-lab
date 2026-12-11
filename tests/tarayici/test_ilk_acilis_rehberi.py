"""G-181: ilk açılış rehberi. Yeni kullanıcıya 4 adımda Vela'nın ne olduğu, veri, ilk strateji ve ilk test gösterilir.

Rehber bir kez görünür (tarayıcı saklamasında `vela.rehber`), her adımda "Geç" ile kapanır, Ayarlar → Rehber'den
yeniden açılır. Diğer tarayıcı testlerinde rehber görülmüş sayılır (`conftest.app`).
"""


def step_text(app):
    return app.page.inner_text("#rehber-adim")


def test_guide_shows_once_walks_four_steps_and_highlights_the_targets(fresh_app):
    app = fresh_app
    app.open()
    app.page.wait_for_selector("#rehber", state="visible")
    assert step_text(app) == "1 / 4"
    text = app.page.inner_text("#rehber")
    assert "yatırım tavsiyesi değildir" in text and "İşlem yapmaz" in text
    assert app.page.is_disabled("#rehber-geri")
    # Her adım bir öğeyi vurgular: liste (veri), hazır stratejiler (ilk strateji), Test et (ilk test).
    targets = []
    for expected in ("2 / 4", "3 / 4", "4 / 4"):
        app.page.click("#rehber-ileri")
        assert step_text(app) == expected
        highlighted = app.page.eval_on_selector_all(".rehber-vurgu", "(nodes) => nodes.map((n) => n.id || n.className)")
        assert len(highlighted) == 1
        targets.append(highlighted[0])
    assert "izleme" in targets[0] and targets[1] == "hazir-stratejiler" and targets[2] == "strateji-test-et"
    app.page.click("#rehber-geri")
    assert step_text(app) == "3 / 4"
    app.page.click("#rehber-ileri")
    assert app.page.inner_text("#rehber-ileri") == "Bitir"
    app.page.click("#rehber-ileri")
    assert app.page.is_hidden("#rehber")
    assert app.page.locator(".rehber-vurgu").count() == 0
    app.page.reload()
    app.wait_until_ready()
    app.page.wait_for_timeout(300)
    assert app.page.is_hidden("#rehber")  # bir kez görünür
    assert app.problems == []


def test_skip_closes_for_good_and_settings_reopen_it(fresh_app):
    app = fresh_app
    app.open()
    app.page.wait_for_selector("#rehber", state="visible")
    app.page.click("#rehber-ileri")
    app.page.click("#rehber-gec")
    assert app.page.is_hidden("#rehber")
    assert app.page.locator(".rehber-vurgu").count() == 0
    app.page.reload()
    app.wait_until_ready()
    app.page.wait_for_timeout(300)
    assert app.page.is_hidden("#rehber")
    # Ayarlar → Rehber: pencere kapanır, rehber ilk adımdan açılır.
    app.page.click("#ayarlar")
    app.page.click("#ayarlar-rehber")
    assert not app.page.eval_on_selector("#ayarlar-penceresi", "(d) => d.open")
    app.page.wait_for_selector("#rehber", state="visible")
    assert step_text(app) == "1 / 4"
    # Escape de geçer.
    app.page.keyboard.press("Escape")
    assert app.page.is_hidden("#rehber")
    assert app.problems == []


def test_guide_does_not_open_when_already_seen(app):
    app.open()
    app.page.wait_for_timeout(300)
    assert app.page.is_hidden("#rehber")
