"""Tarayıcı testleri ve ajanın ekran görüntüsü için sahte veriyle çalışan yerel web sunucusu (G-079, G-082).

İnternete çıkılmaz: her sembol için sabit tohumlu rastgele yürüyüşle günlük ve saatlik mumlar üretilir;
aynı sembol her seferinde aynı grafiği verir. `FAILING_SYMBOLS`'daki semboller veri hatası verir; hata mesajının
ekranda göründüğü bununla test edilir.

Kullanım:
    with RunningServer(store_root) as server:
        ...  # server.url → "http://127.0.0.1:<port>/"
"""

import socket
import threading
import time
import zlib

import numpy as np
import pandas as pd
import uvicorn

from stratlab.data.symbols import get_symbol
from stratlab.web.app import create_app

START, END = "2023-01-02", "2026-11-27"
FAILING_SYMBOLS = frozenset({"SNDK"})


def fake_source(ticker: str, start, end) -> pd.DataFrame:
    """`load_prices` biçiminde sahte kaynak: 2023-01-02 … 2026-11-27 arası iş günleri."""
    if ticker in FAILING_SYMBOLS:
        raise ConnectionError(f"{ticker}: sahte kaynak hatası (test)")
    rng = np.random.default_rng(zlib.crc32(ticker.encode("utf-8")))
    index = pd.bdate_range(START, END, name="date")
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.015, len(index))))
    open_ = np.concatenate([[close[0]], close[:-1]])
    high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.01, len(index)))
    low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.01, len(index)))
    volume = rng.integers(1_000_000, 20_000_000, len(index)).astype(float)
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": volume}, index=index)


def fake_hourly_source(ticker: str) -> pd.DataFrame:
    """`load_hourly` biçiminde sahte saatlik kaynak: 2–5 Kasım 2026, sembolün saat diliminde 10:00–17:00 mumları."""
    if ticker in FAILING_SYMBOLS:
        raise ConnectionError(f"{ticker}: sahte saatlik kaynak hatası (test)")
    timezone = get_symbol(ticker)["timezone"]
    index = pd.DatetimeIndex([pd.Timestamp(f"2026-11-0{day} {hour}:00", tz=timezone)
                              for day in range(2, 6) for hour in range(10, 18)])
    rng = np.random.default_rng(zlib.crc32((ticker + "_1h").encode("utf-8")))
    base = 100.0 + np.cumsum(rng.normal(0, 0.5, len(index)))
    return pd.DataFrame({
        "open": base,
        "high": base + 0.5,
        "low": base - 0.5,
        "close": base + 0.2,
        "volume": 1000.0
    }, index=index)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class RunningServer:
    """Uygulamayı arka planda (ayrı iş parçacığında) boş bir portta çalıştırır."""

    def __init__(self, store_root):
        self.port = free_port()
        app = create_app(source=fake_source, store_root=store_root, hourly_source=fake_hourly_source)
        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="warning"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    def __enter__(self) -> "RunningServer":
        self.thread.start()
        deadline = time.monotonic() + 20
        while not self.server.started:
            if time.monotonic() > deadline or not self.thread.is_alive():
                raise RuntimeError("Sahte veriyle web sunucusu başlamadı.")
            time.sleep(0.05)
        return self

    def __exit__(self, *exc) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=10)
