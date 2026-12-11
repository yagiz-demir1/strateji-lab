"""G-310: makro seriler (işsizlik, büyüme, iş ve tüketici güveni) grafikte, formülde ve strateji kodunda.

Her gün o gün **yayımlanmış** son dönemin değeri yazılır (`published` sütunu); dönem değil yayın günü esas alınır.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from vela.data import external
from vela.indicators import formula, registry
from vela.indicators.external_series import INDICATORS, MACRO_INDICATORS

KINDS = ("issizlik", "buyume", "is_guveni", "tuketici_guveni")
COUNTRIES = ("tr", "us", "de", "uk")


def _write(folder: Path, name: str, rows: list[tuple[str, float, str]]) -> None:
    lines = [f"{p},{v!r},{pub}" for p, v, pub in rows]
    (folder / f"{name}.csv").write_text("period,value,published\n" + "\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def macro_dir(tmp_path, monkeypatch):
    folder = tmp_path / "makro"
    folder.mkdir()
    # Aylık işsizlik: Ocak 10.0 (15 Mart'ta yayımlanır), Şubat 9.0 (15 Nisan).
    _write(folder, "issizlik_tr", [("2026-01-01", 10.0, "2026-03-15"), ("2026-02-01", 9.0, "2026-04-15")])
    # Çeyreklik GSYH seviyesi: 2025 Ç1 100, 2026 Ç1 104 → yıllık büyüme %4 (2026 Ç1 yayını 1 Haziran).
    quarters = pd.date_range("2025-01-01", "2026-01-01", freq="QS")
    levels = [100.0, 101.0, 102.0, 103.0, 104.0]
    _write(folder, "gsyh_us", [(str(q.date()), v, str((q + pd.Timedelta(days=150)).date()))
                               for q, v in zip(quarters, levels)])
    _write(folder, "is_guveni_de", [("2026-01-01", 99.5, "2026-02-15")])
    monkeypatch.setenv("VELA_MAKRO_DIR", str(folder))
    monkeypatch.setenv("VELA_FAIZ_DIR", str(tmp_path / "faiz_yok"))
    return folder


def _prices(start="2026-03-10", periods=80):
    index = pd.bdate_range(start, periods=periods)
    close = pd.Series(np.linspace(100, 120, periods), index=index)
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0})


def test_all_macro_series_are_listed_and_registered():
    names = {item["name"] for item in external.available()}
    for kind in KINDS:
        for country in COUNTRIES:
            indicator = f"{kind}_{country}"
            assert MACRO_INDICATORS[indicator] == f"{kind}:{country}"
            assert INDICATORS[indicator] == f"{kind}:{country}"
            assert f"{kind}:{country}" in names
            defn = registry.get(indicator)
            assert defn.display == "panel" and defn.param_specs == {} and defn.title
    assert registry.get("buyume_tr").levels == (0,)
    assert registry.get("is_guveni_us").levels == (100,)
    assert registry.get("tuketici_guveni_uk").levels == (100,)


def test_value_appears_only_from_publication_day(macro_dir):
    prices = _prices()
    out = registry.compute("issizlik_tr", prices).iloc[:, 0]
    assert np.isnan(out.loc["2026-03-13"])          # Ocak verisi henüz yayımlanmadı
    assert out.loc["2026-03-16"] == 10.0             # 15 Mart pazar: ilk iş günü
    assert out.loc["2026-04-14"] == 10.0
    assert out.loc["2026-04-15"] == 9.0


def test_growth_is_year_over_year_of_published_quarter(macro_dir):
    prices = _prices(start="2026-05-25", periods=10)
    out = registry.compute("buyume_us", prices).iloc[:, 0]
    # 2025 Ç4 (103 / 2024 Ç4 yok) bilinmez; 2026 Ç1 yayınından (1 Haziran) sonra 104/100 → %4.
    assert np.isnan(out.loc["2026-05-29"])
    assert out.loc["2026-06-01"] == pytest.approx(4.0)


def test_missing_file_gives_empty_series(macro_dir):
    out = registry.compute("tuketici_guveni_tr", _prices(periods=5)).iloc[:, 0]
    assert out.isna().all()


def test_no_lookahead_when_data_is_cut(macro_dir):
    prices = _prices()
    for name in ("issizlik_tr", "buyume_us", "is_guveni_de"):
        full = registry.compute(name, prices).iloc[:, 0]
        for cut in (3, 25, 60):
            pd.testing.assert_series_equal(registry.compute(name, prices.iloc[:cut]).iloc[:, 0], full.iloc[:cut])


def test_formula_rule_and_strategy_code_can_use_macro_series(macro_dir):
    from vela.strategies.python_strategy import ProxyG
    from vela.strategies.rules import IndicatorSpec, Rule, rule_signal

    prices = _prices()
    signal = formula.evaluate("issizlik_tr() < 9.5", prices)
    assert not signal.loc["2026-04-14"] and signal.loc["2026-04-15"]
    assert formula.evaluate("is_guveni_de() > 99 and close > 0", prices).all()
    rule = rule_signal(prices, Rule(IndicatorSpec("issizlik_tr"), "<", 9.5))
    assert rule.loc["2026-04-15"] and not rule.loc["2026-04-14"]
    assert ProxyG(prices).issizlik_tr().tolist()[-1] == 9.0


def test_api_lists_macro_series(macro_dir, tmp_path):
    from fastapi.testclient import TestClient

    from vela.web.app import create_app

    prices = _prices()
    app = create_app(source=lambda ticker, start, end: prices, store_root=tmp_path / "depo",
                     results_db=tmp_path / "sonuc.sqlite")
    client = TestClient(app, base_url="http://127.0.0.1:8000")
    listed = {item["name"]: item for item in client.get("/api/indicators").json()}
    assert listed["issizlik_tr"]["title"] == "İşsizlik oranı – Türkiye"
    body = client.get("/api/indicator", params={"symbol": "THYAO.IS", "timeframe": "1d", "name": "issizlik_tr"})
    assert body.status_code == 200, body.text
    values = [point["value"] for point in body.json()["series"][0]["points"]]
    assert values[-1] == 9.0


def test_menu_group_and_english_titles():
    static = Path(__file__).resolve().parents[1] / "src" / "vela" / "web" / "static"
    panel = (static / "js" / "indicator-panel.js").read_text(encoding="utf-8")
    assert "['Makro', [" in panel
    for name in MACRO_INDICATORS:
        assert f"'{name}'" in panel
    import json
    english = json.loads((static / "i18n" / "en.json").read_text(encoding="utf-8"))
    words = {k for section in english.values() if isinstance(section, dict) for k in section}
    assert "Makro" in words
    for name in MACRO_INDICATORS:
        assert registry.get(name).title in words, name
