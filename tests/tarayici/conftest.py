"""Tarayıcı testlerinin ortak ayarları (G-079).

- `server`: sahte veriyle çalışan web sunucusu (bütün testler için bir tane).
- `browser`: Chrome ya da Chromium (bütün testler için bir tane).
- `app`: her test için yeni bir sayfa (`AppPage`): sayfayı açar, mum bilgisini okur, sorunları toplar.

Playwright ya da tarayıcı yoksa testler atlanır (ör. Windows'ta kurulu değil). GitHub'daki testlerde ve ajanın
çalışmasında `STRATLAB_TARAYICI_ZORUNLU=1` olur: o zaman atlamak yerine hata verilir, testler sessizce kaçmaz.
"""

import os

import pytest
from sunucu import RunningServer
from sayfa import PAGE_SIZE, AppPage, launch_browser


def skip_or_fail(reason: str) -> None:
    if os.environ.get("STRATLAB_TARAYICI_ZORUNLU") == "1":
        pytest.fail(reason)
    pytest.skip(reason)


@pytest.fixture(scope="session")
def server(tmp_path_factory):
    with RunningServer(tmp_path_factory.mktemp("depo")) as running:
        yield running


@pytest.fixture(scope="session")
def browser():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        skip_or_fail("Playwright kurulu değil (pip install -r requirements-test.txt).")
    with sync_playwright() as playwright:
        try:
            opened = launch_browser(playwright)
        except RuntimeError as error:
            skip_or_fail(str(error))
        yield opened
        opened.close()


@pytest.fixture
def app(browser, server):
    context = browser.new_context(viewport=PAGE_SIZE, locale="tr-TR")
    page = AppPage(context.new_page(), server.url)
    yield page
    context.close()
