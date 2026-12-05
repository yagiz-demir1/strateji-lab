"""G-096: Çizim araçları 1 tarayıcı testleri: trend çizgisi, yatay çizgi, seçme, taşıma, silme, kilitle, gizle,
hepsini sil, sembol başına kayıt.

Çizim dosyası her test için geçicidir (tests/conftest.py). Tıklamalar #grafik kutusuna göre piksel konumudur;
ana bölme grafiğin üst kısmıdır (sağda fiyat ekseni, altta zaman ekseni).
"""

SYMBOL = "THYAO.IS"


def chart_box(app):
    return app.page.locator("#grafik").bounding_box()


def at(app, x, y):
    box = chart_box(app)
    return box["x"] + x, box["y"] + y


def click(app, x, y):
    app.page.mouse.click(*at(app, x, y))


def drag(app, start, end):
    """Basılı sürükleme; grafik kütüphanesi birkaç hareket görmeden kaydırmaya başlamadığı için 10 adım."""
    app.page.mouse.move(*at(app, *start))
    app.page.mouse.down()
    app.page.mouse.move(*at(app, *end), steps=10)
    app.page.mouse.up()


def wait_count(app, count):
    app._wait("(n) => document.getElementById('grafik').dataset.cizimSayisi === String(n)", count, 10_000,
              f"Grafikte {count} çizim görünmedi")


def saved(app, symbol=SYMBOL, count=None):
    """Sunucuda kayıtlı çizimler; count verilirse o sayıya ulaşana kadar bekler (kayıt eşzamansız)."""
    script = """async ([symbol, count]) => {
      for (let i = 0; i < 50; i += 1) {
        const data = await (await fetch(`/api/drawings?symbol=${encodeURIComponent(symbol)}`)).json();
        if (count === null || data.drawings.length === count) return data.drawings;
        await new Promise((resolve) => setTimeout(resolve, 100));
      }
      return null;
    }"""
    drawings = app.page.evaluate(script, [symbol, count])
    assert drawings is not None, f"Sunucuda {count} çizim olmadı"
    return drawings


def candle_times(app):
    return app.page.evaluate("async () => (await (await fetch('/api/candles?symbol=THYAO.IS')).json())"
                             ".candles.map((c) => c.time)")


def tool(app):
    return app.page.get_attribute("#grafik", "data-cizim-araci")


def add_level(app, y=250):
    app.page.click('[data-arac="yatay"]')
    click(app, 500, y)


def test_trend_line_two_clicks_snaps_to_candles_and_survives_reload(app):
    app.open()
    wait_count(app, 0)
    app.page.click('[data-arac="trend"]')
    assert tool(app) == "trend" and app.page.get_attribute('[data-arac="trend"]', "aria-pressed") == "true"

    click(app, 300, 220)
    app.page.mouse.move(*at(app, 600, 120))  # önizleme
    click(app, 600, 120)
    wait_count(app, 1)
    assert tool(app) == "imlec"  # çizimden sonra imlece döner

    [drawing] = saved(app, count=1)
    assert drawing["type"] == "trend" and len(drawing["points"]) == 2
    first, second = drawing["points"]
    times = set(candle_times(app))
    assert first["time"] in times and second["time"] in times  # noktalar mumun zamanına oturur
    assert first["time"] < second["time"] and second["price"] > first["price"]  # sağa ve yukarı çizildi

    app.open()
    wait_count(app, 1)
    assert app.problems == []


def test_horizontal_line_is_dragged_selected_and_deleted(app):
    app.open()
    add_level(app, 250)
    wait_count(app, 1)
    [before] = saved(app, count=1)
    assert before["type"] == "yatay"

    drag(app, (700, 250), (700, 190))  # yatay çizgi her x'ten tutulur; yukarı = daha yüksek fiyat
    for _ in range(50):  # kayıt eşzamansız: fiyat değişene kadar bekle
        [after] = saved(app, count=1)
        if after["points"][0]["price"] != before["points"][0]["price"]:
            break
        app.page.wait_for_timeout(100)
    assert after["points"][0]["price"] > before["points"][0]["price"]
    assert app.page.get_attribute("#grafik", "data-secili-cizim") == before["id"]

    app.page.keyboard.press("Delete")
    wait_count(app, 0)
    saved(app, count=0)
    assert app.problems == []


def test_escape_cancels_a_trend_line_in_progress(app):
    app.open()
    app.page.click('[data-arac="trend"]')
    click(app, 300, 220)
    app.page.keyboard.press("Escape")
    assert tool(app) == "imlec"
    click(app, 600, 120)  # imleçle tıklama çizim yapmaz
    wait_count(app, 0)
    assert app.problems == []


def test_locked_drawings_do_not_move_or_delete_and_hidden_ones_are_not_selected(app):
    app.open()
    add_level(app, 250)
    wait_count(app, 1)
    [before] = saved(app, count=1)

    app.page.click("#cizim-kilit")
    assert app.page.get_attribute("#cizim-kilit", "aria-pressed") == "true"
    drag(app, (700, 250), (700, 180))
    click(app, 700, 250)
    app.page.keyboard.press("Delete")
    app.page.wait_for_timeout(300)
    assert saved(app, count=1) == [before]
    app.page.click("#cizim-kilit")  # kilidi aç

    app.page.click("#cizim-gizle")
    assert app.page.get_attribute("#grafik", "data-cizimler-gizli") == "true"
    click(app, 700, 250)
    assert app.page.get_attribute("#grafik", "data-secili-cizim") == ""
    app.page.click("#cizim-gizle")
    assert app.page.get_attribute("#grafik", "data-cizimler-gizli") == "false"
    assert app.problems == []


def test_delete_all_needs_two_presses_and_drawings_are_per_symbol(app):
    app.open()
    add_level(app, 200)
    wait_count(app, 1)
    add_level(app, 300)
    wait_count(app, 2)
    saved(app, count=2)

    app.page.click('#sembol-listesi button:has-text("ASELS")')  # başka sembol: çizimleri yok
    app.wait_for_legend("ASELS")
    wait_count(app, 0)
    assert saved(app, symbol="ASELS.IS") == []

    app.page.click('#sembol-listesi button:has-text("THYAO")')  # geri dönünce çizimler yerinde
    app.wait_for_legend("THYAO")
    wait_count(app, 2)
    app.page.click("#cizim-hepsini-sil")
    assert app.page.get_attribute("#cizim-hepsini-sil", "data-onay") == "bekliyor"
    wait_count(app, 2)  # ilk basış silmez
    app.page.click("#cizim-hepsini-sil")
    wait_count(app, 0)
    saved(app, count=0)
    assert app.problems == []


def chart_picture(app):
    app.page.mouse.move(5, 5)  # imleç grafiğin dışında: artı imleci çizilmez
    app.page.wait_for_timeout(150)
    return app.page.locator("#grafik").screenshot()


def test_dragging_a_drawing_does_not_pan_but_empty_area_still_pans(app):
    app.open()
    add_level(app, 250)
    wait_count(app, 1)
    app.page.click("#cizim-kilit")  # kilitli: çizim de yerinden oynamaz, görüntü sadece kayma ile değişir
    click(app, 400, 250)  # seç (seçili çizim kalın çizilir; görüntü sürüklemeden önce bu hâliyle alınır)
    app.page.wait_for_timeout(800)  # sonraki basış çift tıklama sayılmasın (çift tıklamada grafik kaymaz)
    before = chart_picture(app)
    # İkisi de sağa: grafik en yeni mumda durduğu için sola sürükleme zaten kaydırmaz, ölçmez.
    drag(app, (400, 250), (700, 250))  # çizimin üstünden sürükleme: grafik kaymaz
    assert chart_picture(app) == before
    drag(app, (400, 100), (700, 100))  # boş yer: grafik kayar
    assert chart_picture(app) != before
    assert app.problems == []
