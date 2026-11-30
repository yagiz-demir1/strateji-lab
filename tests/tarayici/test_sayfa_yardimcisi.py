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
