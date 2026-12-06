"""Strateji paneli (06.12): Dönem, Maliyet ve Varsayımlar sadece işe yaradıkları sekmede görünür."""

SETTINGS = {"donem": "label:has(#strateji-donem)", "maliyet": "label:has(#strateji-maliyet)", "varsayim": "#varsayimlar"}
EXPECTED = {
    "kod": {"donem", "maliyet", "varsayim"}, "sonuc": {"donem", "maliyet", "varsayim"},
    "islemler": {"donem", "maliyet", "varsayim"},
    "toplu": {"maliyet", "varsayim"}, "param": {"maliyet", "varsayim"},  # hep geliştirme dönemi
    "kayitli": set(), "bugun": set(),  # test yapmaz
}


def test_each_tab_shows_only_the_settings_it_uses(app):
    app.open()
    for tab, expected in EXPECTED.items():
        app.page.click(f'[data-alt-sekme="{tab}"]')
        visible = {name for name, selector in SETTINGS.items() if app.page.is_visible(selector)}
        assert visible == expected, tab
    assert app.page.is_visible("#strateji-test-et")  # test düğmesi her sekmede durur
    assert app.problems == []
