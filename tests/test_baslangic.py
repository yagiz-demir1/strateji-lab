"""İskeletin çalıştığını gösteren ilk test."""

import vela


def test_paket_yukleniyor():
    assert vela.__version__ == "0.1.0"
