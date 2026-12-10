"""Ayarlar → Çıkış (10.12): pencereden çağrılan işlev sunucuyu durdurur ve pencereyi kapatır."""

from vela.web.masaustu import exit_function


class FakeWindow:
    destroyed = 0

    def destroy(self):
        self.destroyed += 1


class FakeServer:
    should_exit = False


def test_exit_stops_server_and_closes_window():
    window, server = FakeWindow(), FakeServer()
    cikis = exit_function(window, {"server": server})
    assert cikis.__name__ == "cikis"  # JavaScript'te window.pywebview.api.cikis
    cikis()
    assert server.should_exit and window.destroyed == 1


def test_exit_without_server_still_closes_window():  # sunucu zaten açıktı (running): sadece pencere
    window = FakeWindow()
    exit_function(window, {})()
    assert window.destroyed == 1
