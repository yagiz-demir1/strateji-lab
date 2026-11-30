"""Tarayıcıyı açma ve sayfayı izleme yardımcıları (G-079): testler ve ekran görüntüsü betiği birlikte kullanır.

Önce bilgisayarda kurulu Chrome denenir (GitHub'ın sunucularında hazır), olmazsa Playwright'ın kendi Chromium'u.
"""

PAGE_SIZE = {"width": 1440, "height": 900}

# Grafik yüklendi ya da hata mesajı çıktı: ikisinden biri olunca sayfa hazırdır.
READY_SCRIPT = """() => {
  const status = document.getElementById('durum')?.textContent ?? '';
  const legend = document.getElementById('mum-bilgisi')?.textContent ?? '';
  return (status && status !== 'Yükleniyor…') || legend.includes('Hacim');
}"""


def launch_browser(playwright):
    """Chromium tabanlı tarayıcıyı başlatır. Açılamazsa RuntimeError (son hatayla)."""
    last_error = None
    for options in ({"channel": "chrome"}, {}):
        try:
            return playwright.chromium.launch(**options)
        except Exception as error:  # kurulu değil ya da açılamadı; sıradakini dene
            last_error = error
    raise RuntimeError(f"Tarayıcı açılamadı: {last_error}")


class AppPage:
    """Uygulama sayfası ve sayfada görülen sorunlar (konsol hataları, JavaScript hataları, 4xx/5xx cevaplar)."""

    def __init__(self, page, base_url: str):
        self.page = page
        self.base_url = base_url
        self.problems: list[str] = []
        page.on("console", lambda msg: self.problems.append(f"konsol: {msg.text}") if msg.type == "error" else None)
        page.on("pageerror", lambda error: self.problems.append(f"JavaScript hatası: {error}"))
        page.on("response", lambda response: self.problems.append(f"{response.status} {response.url}")
                if response.status >= 400 else None)

    def open(self, address: str = "") -> None:
        """Sayfayı açar (ör. address="#AAPL/1w") ve grafik ya da hata mesajı gelene kadar bekler."""
        self.page.goto(self.base_url + address)
        self.wait_until_ready()

    def wait_until_ready(self, timeout: float = 20_000) -> None:
        self.page.wait_for_function(READY_SCRIPT, timeout=timeout)

    def wait_for_legend(self, text: str, timeout: float = 20_000) -> None:
        """Sol üstteki mum bilgisinde `text` görünene ve mumların değerleri (Hacim satırı) gelene kadar bekler.

        Neden ikisi birden: yükleme sırasında başlık hemen değişir, değerler veri gelince yazılır.
        """
        self.page.wait_for_function(
            """(text) => {
              const legend = document.getElementById('mum-bilgisi')?.textContent ?? '';
              return legend.includes(text) && legend.includes('Hacim');
            }""",
            arg=text, timeout=timeout)

    def legend(self) -> str:
        return self.page.inner_text("#mum-bilgisi")

    def status(self) -> str:
        return self.page.inner_text("#durum")
