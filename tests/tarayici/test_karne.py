"""İleri test karnesi (G-171): İleri test sayfasının üstünde kağıt işlem ve sabit stratejilerin gün sayısı, al-tut
farkı, isabet ve hükmü; nedensellik tablosu yoksa zincir bölümünde ne yapılacağı yazar."""

from datetime import UTC, datetime

import sunucu

from vela.ui import saved_strategies

CODE = ('@strateji(ad="Ortalama üstü", parametreler={"n": 10})\ndef o(f, g, p):\n'
        '    ort = g.sma(p.n)\n    return f.close > ort, f.close < ort\n')
LINES = "#karne-stratejiler tbody tr[data-tur]"


def test_scorecard_lists_paper_and_fixed_strategies(app):
    saved_strategies.save_strategy(CODE)
    sunucu.PAPER_CLOCK["now"] = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)
    app.open()
    app.open_workshop("ileri")
    app.page.wait_for_selector("#ileri", state="visible")
    app.page.wait_for_selector(f"{LINES}[data-tur='sabit']")
    assert app.page.locator(f"{LINES}[data-tur='sabit']").count() == 2  # sahte günlükte iki strateji
    fixed = app.page.locator(f"{LINES}[data-tur='sabit']").nth(0).inner_text()
    assert "2 / 63" in fixed and "Erken" in fixed and "GitHub" in fixed
    assert app.page.locator(f"{LINES}[data-hukum='erken']").count() == 2
    # Nedensellik tablosu kurulmadı: ne yapılacağı yazar (zincir tablosu ayrı çizilir)
    app.page.wait_for_function("() => document.getElementById('karne-zincirler').innerText.includes('Veriyi hazırla')")
    assert app.page.locator("#karne-notlar li").count() >= 3

    app.page.wait_for_function("() => document.querySelector('#kagit-strateji option')?.value === 'ortalama-ustu'")
    app.page.fill("#kagit-sembol", "AAPL")
    app.page.click("#kagit-ekle")
    app.page.wait_for_selector("#kagit-takipler tbody tr[data-id]")
    app.page.wait_for_selector(f"{LINES}[data-tur='kagit']")  # yeni takip karneye hemen girer (0 gün)
    sunucu.PAPER_CLOCK["now"] = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
    app.page.click("#kagit-kontrol")
    app.page.wait_for_function("() => document.getElementById('kagit-durum').innerText.includes('yeni kayıt')")
    # Kayıttan sonra karne kendiliğinden yenilenir ("Yenile"ye basmadan)
    app.page.wait_for_function("() => document.querySelector(\"#karne-stratejiler tr[data-tur='kagit']\")"
                               "?.innerText.includes('19 / 63')")
    own = app.page.locator(f"{LINES}[data-tur='kagit']").inner_text()
    assert "Ortalama üstü" in own and "Kağıt · AAPL" in own and "19 / 63" in own and "Erken" in own
    assert app.problems == []
