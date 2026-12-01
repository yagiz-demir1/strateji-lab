"""Tarayıcı testleri için sahte veri sunucusu (G-079, G-084, G-091)."""

import os
import socket
import threading
import time
import uvicorn
import numpy as np
import pandas as pd
import zlib
from stratlab.web.app import create_app
import stratlab.ui.watchlists as watchlists

START, END = "2023-01-02", "2026-11-27"
FAILING_SYMBOLS = ["SNDK"]

def fake_source(ticker, start, end):
    if ticker in FAILING_SYMBOLS:
        raise ValueError(f"Simulated error for {ticker}")
    rng = np.random.default_rng(zlib.crc32(ticker.encode("utf-8")))
    index = pd.bdate_range(START, END, name="date")
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.015, len(index))))
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1e6}, index=index)

def fake_hourly_source(symbol):
    rng = np.random.default_rng(zlib.crc32((symbol + "1h").encode("utf-8")))
    end = pd.Timestamp.now(tz="UTC").floor("h")
    start = end - pd.Timedelta(days=730)
    index = pd.date_range(start, end, freq="h", name="date")
    close = 100 * np.exp(np.cumsum(rng.normal(0.0001, 0.005, len(index))))
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1000}, index=index)

def fake_financials_source(symbol):
    if symbol in FAILING_SYMBOLS:
        raise ValueError(f"Simulated error for {symbol}")
    years_annual = ["2022", "2023", "2024"]
    dates_annual = pd.to_datetime([f"{y}-12-31" for y in years_annual]).tz_localize(None)
    dates_q = pd.to_datetime(["2025-06-30", "2025-09-30"]).tz_localize(None)
    def make_df(dates, rows, vals):
        data = np.array([[v * (1 + i*0.1) for v in vals] for i in range(len(rows))])
        return pd.DataFrame(data, index=rows, columns=dates)
    rows_inc = ["Total Revenue", "Gross Profit", "Operating Income", "Net Income Common Stock Holders"]
    rows_bal = ["Total Assets", "Total Liabilities Net Minority Interest", "Total Equity Gross Minority Interest"]
    rows_cash = ["Changes In Cash", "Free Cash Flow"]
    return {
        "available": True,
        "columns": ["2022", "2023", "2024"],
        "quarterly_columns": ["2025 Ç2", "2025 Ç3"],
        "info": {"longName": "Test Sirketi", "currency": "TRY", "trailingPE": 10.5, "priceToBook": 2.3, "enterpriseToEbitda": 8.4},
        "financials": make_df(dates_annual, rows_inc, [1e9, 1.2e9, 1.5e9]),
        "balance_sheet": make_df(dates_annual, rows_bal, [4e9, 4.5e9, 5e9]),
        "cashflow": make_df(dates_annual, rows_cash, [3e7, 4e7, 5e7]),
        "quarterly_financials": make_df(dates_q, ["Total Revenue"], [3.5e8, 4e8]),
        "quarterly_balance_sheet": make_df(dates_q, ["Total Assets"], [5.1e9, 5.2e9]),
        "quarterly_cashflow": make_df(dates_q, ["Changes In Cash"], [1e7, 1.5e7]),
    }

class RunningServer:
    def __init__(self, store_root):
        self.port = self._free_port()
        self.izleme_yolu = os.path.join(store_root, "test_izleme.json")
        self.eski_yol = os.environ.get("STRATLAB_IZLEME_DOSYASI")
        os.environ["STRATLAB_IZLEME_DOSYASI"] = self.izleme_yolu
        self.eski_builtin = watchlists.BUILTIN
        watchlists.BUILTIN = watchlists.BUILTIN + ("Döviz",)
        self.eski_load = watchlists.load_watchlists
        def mock_load():
            res = self.eski_load()
            if "Döviz" not in res: res["Döviz"] = ["USDTRY=X", "EURTRY=X"]
            return res
        watchlists.load_watchlists = mock_load
        app = create_app(source=fake_source, store_root=store_root, hourly_source=fake_hourly_source, financials_source=fake_financials_source)
        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="warning"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def _free_port(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    def __enter__(self):
        self.thread.start()
        while not self.server.started: time.sleep(0.05)
        return self

    def __exit__(self, *exc):
        self.server.should_exit = True
        self.thread.join(timeout=5)
        watchlists.BUILTIN = self.eski_builtin
        watchlists.load_watchlists = self.eski_load
        if self.eski_yol: os.environ["STRATLAB_IZLEME_DOSYASI"] = self.eski_yol
        else: os.environ.pop("STRATLAB_IZLEME_DOSYASI", None)
