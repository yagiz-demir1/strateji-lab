"""İşlem seçenekleri modülü için testler (G-071)."""

import pytest
from stratlab.ui.options import run_options, options_note


def test_run_options_valid():
    """Geçerli parametrelerle run_options sözlük dönmelidir."""
    opts = run_options(execution="next_open", borrow_bps=50, base_currency="USD", cash=False)
    assert opts["execution"] == "next_open"
    assert opts["borrow_bps"] == 50.0
    assert opts["base_currency"] == "USD"
    assert opts["cash"] is False


def test_run_options_invalid():
    """Geçersiz parametreler ValueError fırlatmalıdır."""
    with pytest.raises(ValueError, match="Bilinmeyen işlem"):
        run_options(execution="invalid")
    with pytest.raises(ValueError, match="negatif"):
        run_options(borrow_bps=-1)
    with pytest.raises(ValueError, match="Bilinmeyen para birimi"):
        run_options(base_currency="EUR")
    with pytest.raises(ValueError, match="boolean"):
        run_options(cash="True")


def test_options_note_scenarios():
    """Farklı senaryolarda Türkçe özet notu doğru üretilmelidir."""
    opts = {"execution": "close", "borrow_bps": 0.0, "base_currency": "local", "cash": True}
    # Normal durum
    note = options_note(opts, "TRY", True)
    assert "Sinyal günü kapanışı" in note
    assert "0 bps" in note
    assert "TRY faizi" in note

    # Faiz verisi yok
    note_no_rates = options_note(opts, "USD", False)
    assert "USD faiz verisi yok (%0)" in note_no_rates

    # Nakit kapalı
    opts_no_cash = opts.copy()
    opts_no_cash["cash"] = False
    note_no_cash = options_note(opts_no_cash, "TRY", True)
    assert "kapalı" in note_no_cash.lower()


def test_note_formats_bps_without_decimal_and_rejects_bool_borrow():
    """İnceleme (Claude, 29.11): "50.0 bps" yerine görev örneğindeki gibi "50 bps"; True ödünç olarak kabul edilmez."""
    note = options_note(run_options(borrow_bps=50.0), cash_currency="USD", rates_found=True)
    assert "Ödünç: 50 bps" in note
    import pytest
    with pytest.raises(ValueError):
        run_options(borrow_bps=True)

