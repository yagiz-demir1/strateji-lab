"""Python ile yazılan strateji birim testleri (G-085)."""

import numpy as np
import pandas as pd
import pytest

import stratlab.indicators.builtin  # noqa: F401
from stratlab.strategies.python_strategy import compile_strategy, lookahead_dates


def small_prices(closes):
    idx = pd.bdate_range("2024-01-01", periods=len(closes))
    c = pd.Series(closes, index=idx, dtype=float)
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1000.0}, index=idx)


def test_basic_logic_and_entry_priority():
    code = """
@strateji(ad="Test")
def test_strat(f, g, p):
    # Fiyat 11.5 üstü giriş, 10 altı veya 12.5 üstü çıkış
    return f.close > 11.5, (f.close < 10) | (f.close > 12.5)
"""
    strategy = compile_strategy(code)
    df = small_prices([10, 12, 11, 9, 13, 8])
    # gün:      0   1   2   3  4   5
    # fiyat:   10  12  11   9  13  8
    # giriş:    F   T   F   F   T  F
    # çıkış:    F   F   F   T   T  T
    # poz:      0   1   1   0   1  0  (13 hem giriş hem çıkış: giriş öncelikli)
    pos = strategy.positions(df)
    assert pos.tolist() == [0, 1, 1, 0, 1, 0]


def test_short_direction_logic():
    code = """
@strateji(ad="Kisa", yon="kisa")
def kisa(f, g, p):
    return f.close > 11.5, f.close < 10
"""
    strategy = compile_strategy(code)
    df = small_prices([10, 12, 11, 9])
    # gün:      0   1   2   3
    # fiyat:   10  12  11   9
    # giriş:    F   T   F   F
    # çıkış:    F   F   F   T
    # poz:      0  -1  -1   0
    assert strategy.positions(df).tolist() == [0, -1, -1, 0]


def test_indicator_shortcuts_and_params():
    code = """
@strateji(ad="RSI", parametreler={"periyot": 14, "esik": 30})
def rsi_strat(f, g, p):
    r = g.rsi(p.periyot)
    return r < p.esik, r > 70
"""
    strategy = compile_strategy(code)
    assert strategy.name == "RSI"
    assert strategy.params == {"periyot": 14, "esik": 30}

    # Rastgele veriyle kayıt sistemindeki RSI ile karşılaştır
    from stratlab.indicators import registry
    rng = np.random.default_rng(85)
    df = small_prices(100 * np.exp(np.cumsum(rng.normal(0, 0.02, 100))))

    # Varsayılanlar
    rsi_vals = registry.compute("rsi", df, window=14)["rsi"]

    def expected(threshold):  # giriş günü 1, (giriş yoksa) çıkış günü 0, arada önceki pozisyon
        events = np.where(rsi_vals < threshold, 1.0, np.where(rsi_vals > 70, 0.0, np.nan))
        return pd.Series(events, index=df.index).ffill().fillna(0.0).astype(int).tolist()

    # İnceleme (30.11): önceki karşılaştırma koşullu olduğu için hiçbir şey sınamıyordu.
    assert strategy.positions(df).tolist() == expected(30)
    assert strategy.positions(df, esik=40).tolist() == expected(40)


def test_multi_output_indicator():
    code = """
@strateji(ad="MACD")
def macd_strat(f, g, p):
    m = g.macd(12, 26, 9)
    return m["macd"] > m["signal"], m["macd"] < m["signal"]
"""
    strategy = compile_strategy(code)
    rng = np.random.default_rng(85)
    df = small_prices(100 * np.exp(np.cumsum(rng.normal(0, 0.02, 100))))
    signals = strategy.signals(df)
    assert isinstance(signals[0], pd.Series)


def test_compile_errors():
    # Sözdizimi
    with pytest.raises(ValueError, match="satır"):
        compile_strategy("@strateji(ad='A')\ndef a(f, g, p)\n return")

    # Dekoratör yok
    with pytest.raises(ValueError, match="işaretli"):
        compile_strategy("def a(f, g, p): return True, True")

    # Birden fazla
    with pytest.raises(ValueError, match="bir"):
        compile_strategy("@strateji(ad='A')\ndef a(f,g,p): return True,True\n@strateji(ad='B')\ndef b(f,g,p): return True,True")


def test_runtime_errors():
    # Bilinmeyen gösterge
    s1 = compile_strategy("@strateji(ad='A')\ndef a(f,g,p): return g.olmayan(), False")
    with pytest.raises(ValueError, match="Bilinmeyen gösterge"):
        s1.signals(small_prices([10, 11]))

    # Bilinmeyen parametre
    s2 = compile_strategy("@strateji(ad='A', parametreler={'x':1})\ndef a(f,g,p): return f.close>p.x, False")
    with pytest.raises(ValueError, match="parametre"):
        s2.signals(small_prices([10, 11]), y=2)

    # Yanlış dönüş tipi
    s3 = compile_strategy("@strateji(ad='A')\ndef a(f,g,p): return f.close")
    with pytest.raises(ValueError, match="iki değer"):
        s3.signals(small_prices([10, 11]))


def test_lookahead_detection():
    # Dürüst strateji
    code_ok = """
@strateji(ad="Dürüst")
def durust(f, g, p):
    return f.close > f.close.shift(1), f.close < f.close.shift(1)
"""
    df = small_prices(np.linspace(10, 20, 100))
    strategy_ok = compile_strategy(code_ok)
    assert lookahead_dates(strategy_ok, df) == []

    # Geleceğe bakan strateji
    code_cheat = """
@strateji(ad="Kahin")
def kahin(f, g, p):
    yarin = f.close.shift(-1)
    return yarin > f.close, yarin < f.close
"""
    strategy_cheat = compile_strategy(code_cheat)
    found = lookahead_dates(strategy_cheat, df)
    assert len(found) > 0
    assert isinstance(found[0], pd.Timestamp)


# --- İnceleme (Claude, 30.11) -----------------------------------------------------------------------------------

def _prices_300():
    rng = np.random.default_rng(114)
    index = pd.bdate_range("2024-01-01", periods=300, name="date")
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 300)))
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0}, index=index)


def test_strategy_that_fails_on_cut_data_is_reported_not_skipped():
    """Kısa veride hata veren strateji (ör. 300. günün fiyatını kullanan) denetimden sessizce geçmez."""
    from stratlab.strategies.python_strategy import compile_strategy, lookahead_dates

    cheat = compile_strategy('''
@strateji(ad="Mutlak gelecek")
def mutlak(f, g, p):
    son = f.close.iloc[299]
    return f.close < son, f.close > son
''')
    df = _prices_300()
    assert lookahead_dates(cheat, df)  # boş değil


def test_unknown_direction_is_rejected():
    from stratlab.strategies.python_strategy import compile_strategy

    with pytest.raises(ValueError, match="yon"):
        compile_strategy("@strateji(ad='A', yon='short')\ndef a(f, g, p):\n    return f.close > 1, f.close < 1\n")


def test_indicator_proxy_behaves_like_a_normal_object_for_private_names():
    from stratlab.strategies.python_strategy import ProxyG

    g = ProxyG(_prices_300())
    assert not hasattr(g, "__deepcopy_hook__")  # "_" ile başlayan adlar gösterge sayılmaz (AttributeError)
    with pytest.raises(ValueError, match="Bilinmeyen gösterge"):
        g.boyle_bir_gosterge_yok()
