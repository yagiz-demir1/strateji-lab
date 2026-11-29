"""G-071 kabul testi: işlem seçenekleri arayüzde (Claude yazdı, 29.11).

Görevin "Bitme şartı" bölümünden önceden yazıldı. Ajan bu dosyayı değiştiremez; kodu bu testleri de geçmeli.
`ui/options.py` yazılana kadar bütün dosya atlanır.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

options = pytest.importorskip("stratlab.ui.options")

APP = Path(__file__).resolve().parents[2] / "src" / "stratlab" / "ui" / "app.py"


class Captured(Exception):
    """run_selected'e verilen argümanları yakalayıp çalışmayı durdurmak için."""


def test_run_options_defaults_and_validation():
    assert options.run_options() == {"execution": "close", "borrow_bps": 0.0, "base_currency": "local", "cash": True}
    chosen = options.run_options(execution="next_open", borrow_bps=50, base_currency="USD", cash=False)
    assert chosen == {"execution": "next_open", "borrow_bps": 50.0, "base_currency": "USD", "cash": False}
    for bad in ({"execution": "yarin"}, {"borrow_bps": -1}, {"base_currency": "EUR"}, {"cash": "evet"}):
        with pytest.raises(ValueError):
            options.run_options(**bad)


def test_labels_cover_every_choice():
    assert set(options.EXECUTION_LABELS) == {"close", "next_open"}
    assert set(options.CURRENCY_LABELS) == {"local", "USD"}
    assert all(isinstance(v, str) and v for v in [*options.EXECUTION_LABELS.values(), *options.CURRENCY_LABELS.values()])


def test_options_note_describes_the_run():
    note = options.options_note({"execution": "next_open", "borrow_bps": 50.0, "base_currency": "USD", "cash": True},
                                cash_currency="USD", rates_found=True)
    assert options.EXECUTION_LABELS["next_open"] in note
    assert "50" in note and "USD" in note
    missing = options.options_note(options.run_options(), cash_currency="TRY", rates_found=False)
    assert "TRY" in missing and "%0" in missing  # faiz verisi yoksa nakit getirisi 0 sayılır, bu söylenmeli
    off = options.options_note(options.run_options(cash=False), cash_currency="TRY", rates_found=True)
    assert "kapalı" in off.lower()


def test_app_shows_option_widgets_with_defaults():
    at = AppTest.from_file(str(APP))
    at.run()
    assert not at.exception
    assert at.sidebar.selectbox(key="execution_select").value == "close"
    assert at.sidebar.number_input(key="borrow_bps_input").value == 0.0
    assert at.sidebar.selectbox(key="currency_select").value == "local"
    assert at.sidebar.checkbox(key="cash_checkbox").value is True


def test_app_passes_chosen_options_to_run_selected(monkeypatch):
    import stratlab.ui.logic as logic

    captured = {}

    def spy(**kwargs):
        captured.update(kwargs)
        raise Captured("durdu")

    monkeypatch.setattr(logic, "run_selected", spy)
    at = AppTest.from_file(str(APP))
    at.run()
    at.sidebar.selectbox(key="execution_select").set_value("next_open")
    at.sidebar.number_input(key="borrow_bps_input").set_value(75.0)
    at.sidebar.selectbox(key="currency_select").set_value("USD")
    at.sidebar.checkbox(key="cash_checkbox").uncheck()
    at.sidebar.button(key="run_button").click()
    at.run()
    assert captured["execution"] == "next_open"
    assert captured["borrow_bps"] == 75.0
    assert captured["base_currency"] == "USD"
    assert captured["cash"] is False
