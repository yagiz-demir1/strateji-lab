"""Korumalı strateji çalıştırma ortamı (sandbox) testleri (G-093)."""

import sys
import numpy as np
import pandas as pd
import pytest

from stratlab.strategies import sandbox


def sample_prices(n=100):
    idx = pd.bdate_range("2024-01-01", periods=n, name="date")
    c = 100.0 + np.arange(n)
    return pd.DataFrame(
        {"open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 1000.0},
        index=idx,
    )


def test_check_code_disallows_forbidden_imports():
    code = "import os\n\n@strateji(ad='test')\ndef s(f, g, p): return f.close > 0, f.close < 0"
    with pytest.raises(ValueError, match="İzin verilmeyen içe aktarma: os"):
        sandbox.check_code(code)

    code_from = "from sys import argv\n\n@strateji(ad='test')\ndef s(f, g, p): return f.close > 0, f.close < 0"
    with pytest.raises(ValueError, match="İzin verilmeyen içe aktarma: sys"):
        sandbox.check_code(code_from)


def test_check_code_disallows_forbidden_names():
    names = ["open", "eval", "exec", "compile", "__import__", "importlib"]
    for name in names:
        code = f"@strateji(ad='test')\ndef s(f, g, p):\n    {name}('x')\n    return f.close > 0, f.close < 0"
        with pytest.raises(ValueError, match="İzin verilmeyen ad"):
            sandbox.check_code(code)


def test_check_code_allows_open_price_attribute_but_not_open_call():
    """f.open açılış fiyatıdır (G-085); sadece open(...) çağrısı yasak (G-103'te bulunan hata)."""
    sandbox.check_code("@strateji(ad='Boşluk')\ndef b(f, g, p):\n    return f.open > f.close.shift(1), f.close < f.open")
    for code in ("x = open('dosya.txt')", "x = f.eval('1')", "x = pd.io.common.__import__"):
        with pytest.raises(ValueError, match="İzin verilmeyen ad"):
            sandbox.check_code(f"@strateji(ad='t')\ndef s(f, g, p):\n    {code}\n    return f.close > 0, f.close < 0")


def test_check_code_reports_syntax_error():
    code = "@strateji(ad='test')\ndef s(f, g, p):\n    return f.close >\n"
    with pytest.raises(ValueError, match="satır 3"):
        sandbox.check_code(code)


def test_check_code_allowed_imports_pass():
    code = """
import math
import statistics
import numpy as np
import pandas as pd

@strateji(ad="İzinli")
def izinli(f, g, p):
    return f.close > 0, f.close < 0
"""
    sandbox.check_code(code)


def test_run_strategy_code_basic_execution():
    code = """
@strateji(ad="Basit", parametreler={"esik": 105})
def basit(f, g, p):
    return f.close > p.esik, f.close < p.esik
"""
    df = sample_prices(20)
    res = sandbox.run_strategy_code(code, df, params={"esik": 110})
    assert res["name"] == "Basit"
    assert res["direction"] == "uzun"
    assert res["params"] == {"esik": 110}
    assert isinstance(res["positions"], pd.Series)
    assert len(res["positions"]) == len(df)
    assert isinstance(res["lookahead"], list)


def test_run_strategy_code_timeout():
    code = """
@strateji(ad="Sonsuz")
def sonsuz(f, g, p):
    while True:
        pass
    return f.close > 0, f.close < 0
"""
    df = sample_prices(20)
    with pytest.raises(ValueError, match="zaman sınırı"):
        sandbox.run_strategy_code(code, df, timeout=1.0)


def test_run_strategy_code_runtime_error_passed_through():
    code = """
@strateji(ad="Hata")
def hata(f, g, p):
    x = 1 / 0
    return f.close > 0, f.close < 0
"""
    df = sample_prices(20)
    with pytest.raises(ValueError, match="division by zero"):
        sandbox.run_strategy_code(code, df)


def test_run_strategy_code_lookahead_reported():
    code = """
@strateji(ad="Lookahead")
def la(f, g, p):
    yarin = f.close.shift(-1)
    return (yarin > f.close).fillna(False), (yarin < f.close).fillna(False)
"""
    df = sample_prices(100)
    res = sandbox.run_strategy_code(code, df)
    assert len(res["lookahead"]) > 0


def test_subsequent_runs_work_after_failure():
    code_err = """
@strateji(ad="Hata")
def h(f, g, p):
    return f.close > 0, f.close < 0
"""
    df = sample_prices(20)
    with pytest.raises(ValueError):
        sandbox.run_strategy_code("@strateji(ad='err')\ndef e(f, g, p):\n    while True: pass", df, timeout=1.0)

    res = sandbox.run_strategy_code(code_err, df)
    assert res["name"] == "Hata"
