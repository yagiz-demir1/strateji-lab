"""Strateji atölyesi (Yağız, 06.12): geçmiş, ileri test ve araştırma tek başlık altında, alt başlık olarak."""


def test_workshop_groups_three_pages_under_one_heading(app):
    app.open()
    assert app.page.is_hidden("#atolye-sekmeleri") and app.page.is_hidden("#sayfa-gecmis")
    app.page.click("#sayfa-atolye")  # ilk açılış: sonuç geçmişi
    app.page.wait_for_selector("#gecmis", state="visible")
    assert app.page.get_attribute("#sayfa-atolye", "aria-pressed") == "true"
    names = app.page.locator("#atolye-sekmeleri button").all_text_contents()
    assert names == ["Sonuç geçmişi", "İleri test", "Yapay zeka araştırması", "Nedensellik"]  # G-146: dördüncü alt sayfa

    app.page.click("#sayfa-ileri")
    app.page.wait_for_selector("#ileri", state="visible")
    assert app.page.is_hidden("#gecmis") and app.page.is_visible("#atolye-sekmeleri")
    assert app.page.get_attribute("#sayfa-ileri", "aria-pressed") == "true"
    assert app.page.get_attribute("#sayfa-gecmis", "aria-pressed") == "false"

    app.page.click("#sayfa-atolye")  # atölye açıkken başlığa basmak grafiğe döndürür
    app.page.wait_for_selector("#ileri", state="hidden")
    assert app.page.is_visible("#grafik") and app.page.is_hidden("#atolye-sekmeleri")
    assert app.page.get_attribute("#sayfa-atolye", "aria-pressed") == "false"
    app.page.click("#sayfa-atolye")  # son açılan alt sayfa hatırlanır
    app.page.wait_for_selector("#ileri", state="visible")

    app.open_market("piyasa")  # atölye dışı sayfada alt başlıklar gizlenir
    app.page.wait_for_selector("#piyasa", state="visible")
    assert app.page.is_hidden("#atolye-sekmeleri")
    assert app.page.get_attribute("#sayfa-atolye", "aria-pressed") == "false"
    app.page.go_back()  # tarayıcının geri tuşu atölyeye döner
    app.page.wait_for_selector("#ileri", state="visible")
    assert app.page.is_visible("#atolye-sekmeleri")
    assert app.problems == []
