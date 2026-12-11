"""11.12 (Yağız, G-231): endekse göre göreli güç (Mansfield).

göreli güç = 100 · (oran / oranın `window` mumluk ortalaması − 1), oran = hisse kapanışı / endeks kapanışı.
Endeks sayı koduyla seçilir (0 = sembolün kendi piyasası). Endeks fiyatı grafik isteğinde okunur; testler sahte
kaynak kullanır, gerçek Yahoo'ya gitmez.
"""

import numpy as np
import pandas as pd
import pytest

from vela.indicators import formula, registry
from vela.indicators import relative


def _frame(close, index):
    close = pd.Series(close, index=index, dtype=float)
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0})


def _stock(n=80, symbol="THYAO.IS", seed=1):
    index = pd.bdate_range("2026-01-01", periods=n)
    rng = np.random.default_rng(seed)
    prices = _frame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, n))), index)
    prices.attrs.update(symbol=symbol, timeframe="1d")
    return prices


def _bench(n=80, seed=2):
    index = pd.bdate_range("2026-01-01", periods=n)
    rng = np.random.default_rng(seed)
    return _frame(1000 * np.exp(np.cumsum(rng.normal(0, 0.01, n))), index)


class Loader:
    def __init__(self, frames):
        self.frames = frames
        self.calls = []

    def __call__(self, symbol, timeframe):
        self.calls.append((symbol, timeframe))
        return self.frames[symbol]


def _expected(stock_close, bench_close, window):
    ratio = stock_close / bench_close
    return 100 * (ratio / ratio.rolling(window).mean() - 1)


def test_registered_as_numeric_panel_indicator():
    definition = registry.get("goreli_guc")
    assert definition.display == "panel" and definition.outputs == ["goreli_guc"]
    assert set(definition.param_specs) == {"endeks", "window"}
    assert definition.param_specs["endeks"]["max"] == max(relative.INDEXES)


def test_auto_index_uses_the_symbols_own_market_on_the_same_day():
    stock, bench = _stock(), _bench()
    loader = Loader({"XU100.IS": bench})
    with relative.use_loader(loader):
        result = registry.compute("goreli_guc", stock, endeks=0, window=20)["goreli_guc"]
    assert loader.calls == [("XU100.IS", "1d")]
    expected = _expected(stock["close"], bench["close"], 20)
    pd.testing.assert_series_equal(result, expected, check_names=False)


def test_index_of_another_market_uses_its_previous_close():
    stock, bench = _stock(), _bench()
    with relative.use_loader(Loader({"^GSPC": bench})):
        result = registry.compute("goreli_guc", stock, endeks=2, window=20)["goreli_guc"]
    expected = _expected(stock["close"], bench["close"].shift(1), 20)  # S&P aynı gün BIST'ten sonra kapanır
    pd.testing.assert_series_equal(result, expected, check_names=False)


def test_missing_index_days_use_the_last_known_value():
    stock, bench = _stock(), _bench()
    holes = bench.drop(bench.index[[30, 31]])
    with relative.use_loader(Loader({"XU100.IS": holes})):
        result = registry.compute("goreli_guc", stock, endeks=1, window=5)["goreli_guc"]
    filled = holes["close"].reindex(stock.index).ffill()
    pd.testing.assert_series_equal(result, _expected(stock["close"], filled, 5), check_names=False)


def test_without_loader_or_index_data_values_are_empty():
    stock = _stock()
    assert registry.compute("goreli_guc", stock)["goreli_guc"].isna().all()
    with relative.use_loader(Loader({})):  # endeks verisi okunamıyor
        assert registry.compute("goreli_guc", stock, endeks=3)["goreli_guc"].isna().all()
    bare = stock.copy()
    bare.attrs = {}
    with relative.use_loader(Loader({"XU100.IS": _bench()})):
        assert registry.compute("goreli_guc", bare, endeks=0)["goreli_guc"].isna().all()  # sembol bilinmiyor


def test_index_code_must_be_in_range():
    with pytest.raises(ValueError):
        registry.compute("goreli_guc", _stock(), endeks=len(relative.INDEXES))


def test_does_not_look_ahead():
    stock, bench = _stock(200), _bench(200)
    with relative.use_loader(Loader({"XU100.IS": bench, "^GSPC": bench})):
        for code in (0, 2):
            full = registry.compute("goreli_guc", stock, endeks=code)
            for cut in (60, 121, 199):
                part = stock.iloc[:cut]
                part.attrs = dict(stock.attrs)
                pd.testing.assert_frame_equal(registry.compute("goreli_guc", part, endeks=code), full.iloc[:cut])


def test_works_in_formulas():
    stock = _stock()
    with relative.use_loader(Loader({"XU100.IS": _bench()})):
        signal = formula.evaluate(formula.parse_formula("goreli_guc(0, 20) > 0"), stock)
    assert signal.dtype == bool and signal.iloc[25:].any()


def test_api_computes_relative_strength(tmp_path):
    from fastapi.testclient import TestClient

    from vela.web.app import create_app

    stock, bench = _stock(60), _bench(60)
    frames = {"THYAO.IS": stock, "XU100.IS": bench}
    app = create_app(source=lambda ticker, start, end: frames[ticker].copy(), store_root=tmp_path / "depo",
                     results_db=tmp_path / "sonuc.sqlite")
    client = TestClient(app, base_url="http://127.0.0.1:8000")
    body = client.get("/api/indicator", params={"symbol": "THYAO.IS", "timeframe": "1d", "name": "goreli_guc",
                                                "window": 10})
    assert body.status_code == 200, body.text
    points = body.json()["series"][0]["points"]
    assert len(points) == 60 - 9
    assert all(np.isfinite(point["value"]) for point in points)


def test_title_has_english_translation():
    import json

    from vela.web.app import STATIC_DIR

    exact = json.loads((STATIC_DIR / "i18n" / "en.json").read_text(encoding="utf-8"))["exact"]
    assert registry.get("goreli_guc").title in exact


def test_window_zero_draws_the_plain_ratio():
    stock, bench = _stock(), _bench()
    with relative.use_loader(Loader({"XU100.IS": bench})):
        result = registry.compute("goreli_guc", stock, endeks=1, window=0)["goreli_guc"]
    pd.testing.assert_series_equal(result, 100 * stock["close"] / bench["close"], check_names=False)


def test_stale_index_data_is_not_carried_forward():
    stock, bench = _stock(), _bench()
    with relative.use_loader(Loader({"XU100.IS": bench.iloc[:50]})):  # endeks verisi 30 gün önce bitmiş
        result = registry.compute("goreli_guc", stock, endeks=1, window=0)["goreli_guc"]
    assert result.iloc[:55].notna().all()  # 5 mumluk boşluk (tatil) doldurulur
    assert result.iloc[56:].isna().all()


def test_duplicate_index_rows_do_not_break_it():
    stock, bench = _stock(), _bench()
    doubled = pd.concat([bench, bench.iloc[[10]]]).sort_index()
    with relative.use_loader(Loader({"XU100.IS": doubled})):
        result = registry.compute("goreli_guc", stock, endeks=1, window=0)["goreli_guc"]
    assert result.notna().all()


def test_api_refuses_another_source_timeframe(tmp_path):
    from fastapi.testclient import TestClient

    from vela.web.app import create_app

    stock = _stock(60)
    app = create_app(source=lambda ticker, start, end: stock.copy(), store_root=tmp_path / "depo",
                     results_db=tmp_path / "sonuc.sqlite")
    client = TestClient(app, base_url="http://127.0.0.1:8000")
    body = client.get("/api/indicator", params={"symbol": "THYAO.IS", "timeframe": "1d", "name": "goreli_guc",
                                                "source_timeframe": "1w"})
    assert body.status_code == 400
