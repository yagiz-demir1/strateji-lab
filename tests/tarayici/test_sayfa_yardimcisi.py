"""Tarayıcı test yardımcısı: sayfa açılmazsa hata mesajı sayfadaki JavaScript hatasını da söyler (30.11).

Neden: G-081'de bir içe aktarma hatası sayfayı açılmaz yaptı; testler sadece "20 saniyede hazır olmadı" dediği
için ajan üç denemede de asıl hatayı göremedi.
"""

import pytest

BROKEN_PAGE = """<!DOCTYPE html><html><body><div id="durum"></div>
<script type="module">import { yok } from 'data:text/javascript,export const var_olan = 1;';</script>
</body></html>"""


def test_timeout_message_contains_the_page_errors(app):
    app.page.route("**/bozuk.html", lambda route: route.fulfill(status=200, content_type="text/html",
                                                                  body=BROKEN_PAGE))
    with pytest.raises(AssertionError) as error:
        app.page.goto(app.base_url + "bozuk.html")
        app.wait_until_ready(timeout=1_500)
    message = str(error.value)
    assert "hazır olmadı" in message
    assert "yok" in message  # tarayıcının hata metni: içe aktarılan ad bulunamadı


def test_legend_timeout_message_contains_the_page_errors(app):
    app.page.route("**/bozuk.html", lambda route: route.fulfill(status=200, content_type="text/html",
                                                                  body=BROKEN_PAGE))
    app.page.goto(app.base_url + "bozuk.html")
    with pytest.raises(AssertionError, match="yok"):
        app.wait_for_legend("THYAO", timeout=1_500)


def test_waits_fail_after_ten_seconds_not_thirty():
    """Ekran bozulunca her bekleme 30 sn sürmesin: sayfanın varsayılan bekleme süresi 10 sn (01.12)."""
    from sayfa import DEFAULT_TIMEOUT, AppPage

    class FakePage:
        timeout = None

        def set_default_timeout(self, value):
            self.timeout = value

        def on(self, *_):
            pass

    page = FakePage()
    AppPage(page, "http://127.0.0.1:1/")
    assert page.timeout == DEFAULT_TIMEOUT == 10_000

