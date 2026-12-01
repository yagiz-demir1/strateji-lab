"""Tarayıcı testleri için sahte veriyle çalışan yerel web sunucusu (G-079, G-088)."""
import socket
import threading
import time
import zlib
import numpy as np
import pandas as pd
import uvicorn
from stratlab.web.app import create_app

def fake_source(ticker, start, end):
    if ticker == "SNDK":
        raise ValueError("veri alınamadı")
    # test_hourly_timeframes_are_disabled_until_hourly_data için yeterli veri döndürür.
    rng = np.random.default_rng(zlib.crc32(ticker.encode("utf-8")))
    index = pd.date_range("2023-01-01", "2026-11-28", freq="D", name="date")
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.015, len(index))))
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1e6}, index=index)

def fake_hourly_source(ticker, start=None, end=None):
    rng = np.random.default_rng(zlib.crc32(ticker.encode("utf-8")))
    index = pd.date_range("2024-11-01", "2024-11-30", freq="h", name="date", tz="UTC")
    close = 100 * np.exp(np.cumsum(rng.normal(0.0001, 0.005, len(index))))
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1e4}, index=index)

def fake_financials_source(symbol):
    if "XU100" in symbol:
        return {"available": False, "message": f"{symbol} için finansal tablo verisi bulunmuyor."}

    dates = pd.to_datetime(["2024-12-31", "2023-12-31"])
    q_dates = pd.to_datetime(["2024-09-30", "2024-06-30"])

    # get_financials (fundamentals.py) özet oranları info üzerinden de alabilir
    return {
        "info": {
            "longName": "Test Şirketi",
            "currency": "TRY",
            "marketCap": 404000000000,
            "market_cap": 404000000000,
            "trailingPE": 4.1,
            "pe": 4.1,
            "priceToBook": 1.2,
            "pb": 1.2,
            "dividendYield": 0.05,
            "div_yield": 0.05,
            "quoteType": "EQUITY"
        },
        "income_stmt": pd.DataFrame({
            "Total Revenue": [200e9, 100e9],
            "Gross Profit": [50e9, 20e9],
            "Net Income Common Stock Holders": [30e9, 10e9],
            "Net Income": [30e9, 10e9],
            "EBITDA": [40e9, 20e9]
        }, index=dates),
        "quarterly_income_stmt": pd.DataFrame({
            "Total Revenue": [60e9, 50e9],
            "Gross Profit": [15e9, 12e9],
            "Net Income Common Stock Holders": [8e9, 7e9],
            "Net Income": [8e9, 7e9],
            "EBITDA": [12e9, 10e9]
        }, index=q_dates),
        "balance_sheet": pd.DataFrame({
            "Total Assets": [1e11, 0.8e11],
            "Total Equity Gross Minority Interest": [8e10, 6e10],
            "Stockholders Equity": [8e10, 6e10]
        }, index=dates),
        "quarterly_balance_sheet": pd.DataFrame({
            "Total Assets": [3e10, 2e10],
            "Total Equity Gross Minority Interest": [2.5e10, 2e10],
            "Stockholders Equity": [2.5e10, 2e10]
        }, index=q_dates),
        "cashflow": pd.DataFrame({"Free Cash Flow": [2e10, 1e10]}, index=dates),
        "quarterly_cashflow": pd.DataFrame({"Free Cash Flow": [0.5e10, 0.4e10]}, index=q_dates),
    }

class RunningServer:
    def __init__(self, store_root):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        self.port = s.getsockname()[1]
        s.close()
        app = create_app(source=fake_source, store_root=store_root, hourly_source=fake_hourly_source, financials_source=fake_financials_source)
        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="warning"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}/"

    def __enter__(self):
        self.thread.start()
        while not self.server.started:
            time.sleep(0.05)
        return self

    def __exit__(self, *exc):
        self.server.should_exit = True
        self.thread.join(timeout=5)
