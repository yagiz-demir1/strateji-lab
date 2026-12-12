"""G-440: açılışta izleme listesinin fiyatları her sembol için bir kez sorulur.

12.12 ölçümü: liste açılışta iki kez çiziliyordu; ilk parçanın (10 sembol) cevabı gelmeden ikinci çizim aynı parçayı
yeniden soruyordu. Gerçek veride bu, ilk açılışta aynı sembollerin ikinci bir isteği ve tarayıcının sunucuya açtığı
6 bağlantıdan birinin boşa tutulması demekti.
"""

from urllib.parse import parse_qs, urlparse


def test_watchlist_quotes_are_requested_once_per_symbol(app):
    asked: list[str] = []
    app.page.on("request", lambda request: asked.extend(
        parse_qs(urlparse(request.url).query).get("symbols", [""])[0].split(","))
        if "/api/quotes" in request.url else None)
    app.open()
    app._wait("() => { const rows = [...document.querySelectorAll('#sembol-listesi li[data-sembol] .fiyat')];"
              " return rows.length > 0 && rows.every((cell) => cell.textContent.trim() !== ''); }",
              None, 30_000, "listedeki bütün fiyatlar")
    app.page.wait_for_timeout(500)  # geç kalan bir istek de sayılsın
    repeated = sorted({symbol for symbol in asked if asked.count(symbol) > 1})
    assert asked, "fiyat isteği hiç gitmedi"
    assert not repeated, f"aynı sembolün fiyatı birden çok kez soruldu: {repeated}"
    assert not app.problems
