"""G-071 kabul testi: işlem seçenekleri (Claude yazdı, 29.11).

Görevin "Bitme şartı" bölümünden önceden yazıldı. Ajan bu dosyayı değiştiremez; kodu bu testleri de geçmeli.
`ui/options.py` yazılana kadar bütün dosya atlanır.
Streamlit ekranını çalıştıran iki test, Streamlit arayüzü kaldırılınca çıkarıldı (G-107, 05.12, Yağız'ın kararı).
"""

import pytest

options = pytest.importorskip("stratlab.ui.options")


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
