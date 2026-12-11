"""Pencere bekçisi (11.12, "Failed to fetch"): ikinci açılan Vela ilk kopyanın sunucusunu kullanır; o kopya
kapanınca pencere sunucusuz kalıyordu. Bekçi bunu fark edip kendi sunucusunu başlatır ve pencereyi ona bağlar."""

import http.server
import socket
import threading

from vela.web import masaustu


def _closed_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_server_gone_only_when_nobody_listens():
    assert masaustu.server_gone(_closed_port()) is True

    class Busy(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # hata veren ama açık sunucu "gitmiş" sayılmaz
            self.send_response(500)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Busy)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert masaustu.server_gone(server.server_address[1]) is False
    finally:
        server.shutdown()


def _run(gone_answers, own_alive=lambda: False, new_port=8001):
    answers = iter(gone_answers)
    stop = threading.Event()
    started, reloaded = [], []

    def gone(port):
        try:
            return next(answers)
        except StopIteration:
            stop.set()
            return False

    def start_own():
        started.append(True)
        return new_port

    state = {"port": 8000}
    masaustu.watch_server(state, gone=gone, own_alive=own_alive, start_own=start_own,
                          reload=reloaded.append, stop=stop, interval=0)
    return state, started, reloaded


def test_window_takes_over_when_the_other_copy_closes():
    state, started, reloaded = _run([False, True, True, False])
    assert started == [True] and reloaded == [8001] and state["port"] == 8001


def test_one_missed_check_is_not_enough():  # kısa bir kopukluk için sunucu açılmaz
    _, started, reloaded = _run([True, False, True, False])
    assert started == [] and reloaded == []


def test_own_running_server_is_never_replaced():
    _, started, _ = _run([True, True, True], own_alive=lambda: True)
    assert started == []


def test_failed_takeover_is_tried_again_later():
    _, started, reloaded = _run([True, True, True, True], new_port=None)
    assert len(started) == 2 and reloaded == []
