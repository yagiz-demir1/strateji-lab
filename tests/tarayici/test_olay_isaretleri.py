"""Grafikte temettü, bölünme ve bilanço işaretleri (07.12): basınca kısa detay açılır, düğmeyle gizlenir.

Sahte olaylar `sunucu.fake_events_source`'ta (bütün hisselerde aynı): 2 temettü, 1 bölünme, 3 geçmiş bilanço.
"""

COUNT = "() => document.querySelector('#olay-katmani')?.dataset.olaySayisi"


def wait_for_events(app, count: str):
    app._wait(f"() => ({COUNT})() === '{count}'", None, 10_000, f"{count} olay işareti beklenirken")


def visible_badges(app):
    return app.page.locator("#olay-katmani .olay-isareti")


def test_daily_places_all_but_draws_only_visible(app):
    # Günlük grafikte son 200 mum (2026 başı → 27.11.2026) görünür: 6 olay yerleşir, hiçbiri o aralıkta değil.
    app.open("#AAPL/1d")
    wait_for_events(app, "6")
    assert visible_badges(app).count() == 0
    assert not app.problems, app.problems


def test_click_shows_detail_and_toggle_hides(app):
    # Haftalık grafikte 200 mum bütün veriyi (2023–2026) kapsar: bütün işaretler görünür.
    app.open("#AAPL/1w")
    wait_for_events(app, "6")
    badges = visible_badges(app)
    assert sorted(badges.all_inner_texts()) == ["B", "B", "B", "T", "T", "÷"]

    app.page.locator("#olay-katmani .olay-isareti.bolunme").click()
    popup = app.page.locator("#olay-detayi")
    assert popup.is_visible()
    text = popup.inner_text()
    assert "Bölünme" in text and "2:1" in text and "1 hisse → 2 hisse" in text

    # Beklentinin üstündeki bilanço yeşil, altındaki kırmızı.
    assert app.page.locator("#olay-katmani .olay-isareti.bilanco.yukari").count() == 1
    assert app.page.locator("#olay-katmani .olay-isareti.bilanco.asagi").count() == 1
    app.page.locator("#olay-katmani .olay-isareti.bilanco.yukari").click()
    text = popup.inner_text()
    assert "Bilanço" in text and "1,30" in text and "1,10" in text and "+%18,2" in text

    # Boş yere basınca kapanır.
    app.page.mouse.click(400, 200)
    assert not popup.is_visible()

    # Düğmeyle gizlenir ve tekrar açılır.
    app.page.click("#olay-isaretleri")
    assert badges.count() == 0
    assert app.page.get_attribute("#olay-isaretleri", "aria-pressed") == "false"
    app.page.click("#olay-isaretleri")
    assert badges.count() == 6
    assert not app.problems, app.problems


def test_no_events_for_index(app):
    app.open("#XU100.IS/1w")
    wait_for_events(app, "0")
    assert visible_badges(app).count() == 0
    assert not app.problems, app.problems
