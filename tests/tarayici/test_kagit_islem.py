"""Kağıt işlem kaydı (07.12): İleri test sayfasında kayıtlı stratejiyi takibe alma, kaydetme, backtestle
karşılaştırma, işlem listesi, durdurma ve silme."""

from datetime import UTC, datetime

import sunucu

from vela.ui import saved_strategies

CODE = ('@strateji(ad="Ortalama üstü", parametreler={"n": 10})\ndef o(f, g, p):\n'
        '    ort = g.sma(p.n)\n    return f.close > ort, f.close < ort\n')
ROWS = "#kagit-takipler tbody tr[data-id]"


def test_paper_tracking_is_recorded_and_compared(app):
    saved_strategies.save_strategy(CODE)
    sunucu.PAPER_CLOCK["now"] = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)
    app.open()
    app.open_workshop("ileri")
    app.page.wait_for_selector("#ileri", state="visible")
    app.page.wait_for_function("() => document.getElementById('kagit-takipler').innerText.includes('Henüz takip yok')")
    app.page.wait_for_function("() => document.querySelector('#kagit-strateji option')?.value === 'ortalama-ustu'")
    app.page.fill("#kagit-sembol", "AAPL")
    app.page.click("#kagit-ekle")
    app.page.wait_for_selector(ROWS)
    assert app.page.get_attribute("#kagit-durum", "data-durum") == "tamam"
    assert "Ortalama üstü" in app.page.inner_text(ROWS) and "AAPL" in app.page.inner_text(ROWS)

    sunucu.PAPER_CLOCK["now"] = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)  # 2–27 Kasım kesinleşti
    app.page.click("#kagit-kontrol")
    app.page.wait_for_function("() => document.getElementById('kagit-durum').innerText.includes('yeni kayıt')")
    assert "20 yeni kayıt" in app.page.inner_text("#kagit-durum")
    row = app.page.locator(ROWS).nth(0)
    row.click()
    app.page.wait_for_selector("#kagit-ayrinti", state="visible")
    app.page.wait_for_selector("#kagit-semboller tbody tr[data-sembol='AAPL']")
    summary = app.page.inner_text("#kagit-ayrinti-ozet")
    assert "Backtest" in summary and "Uyuşmayan gün: 0" in summary  # dürüst strateji: kağıt = backtest
    assert app.page.locator("#kagit-islemler tbody tr[data-sembol='AAPL']").count() >= 1
    assert "(geç)" in app.page.inner_text("#kagit-islemler")  # kaçan günler sonradan yazıldı
    assert app.page.is_hidden("#kagit-uyusmayan-kutu")

    app.page.uncheck(f"{ROWS} input[data-islem='ac-kapa']")
    # Liste yeniden çizilip ayrıntı yeniden yüklenene kadar beklenir: yoksa ilk "Sil" basışı eski düğmede kalır.
    app.page.wait_for_selector("#kagit-takipler tbody tr[data-acik='false']")
    app.page.wait_for_function("() => document.getElementById('kagit-durum').dataset.durum !== 'calisiyor'")
    app.page.click(f"{ROWS} button[data-islem='sil']")
    app.page.click(f"{ROWS} button[data-islem='sil']")  # iki basışlı onay
    app.page.wait_for_function("() => document.getElementById('kagit-takipler').innerText.includes('Henüz takip yok')")
    assert app.page.is_hidden("#kagit-ayrinti")
    assert app.problems == []


def test_default_symbol_is_filled_before_the_lists_arrive(app):
    """08.12: varsayılan sembol, liste cevabı beklenmeden yazılır. Eskiden iki cevaptan sonra yazılıyordu; o an
    kutuya yazmaya başlayan kişinin (ve testin) yazdığı sembolün önüne eklenebiliyordu ("THYAO.ISAAPL")."""
    held = []
    app.page.route("**/api/research/universes", lambda route: held.append(route))  # liste cevabı bekletilir
    app.open()
    app.open_workshop("ileri")
    app.page.wait_for_selector("#ileri", state="visible")
    app.page.wait_for_function("() => document.querySelector('#kagit-strateji option') !== null")
    assert len(held) == 1
    assert app.page.input_value("#kagit-sembol") == app.page.evaluate("() => location.hash.slice(1).split('/')[0]")

    app.page.fill("#kagit-sembol", "AAPL")
    held[0].continue_()
    app.page.wait_for_function("() => document.querySelector('#kagit-liste option') !== null")
    assert app.page.input_value("#kagit-sembol") == "AAPL"
    assert app.problems == []
