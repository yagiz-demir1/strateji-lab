"""G-079, G-088: Ekran görüntüsü alma betiğı."""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright
from sunucu import RunningServer
from sayfa import PAGE_SIZE, AppPage, launch_browser

SCREENS = {
    "ana.png": "",
    "finansallar.png": "#THYAO.IS/finansallar"
}


def main():
    # Test verilerinin saklanacağı geçici bir klasör.
    depo = Path(".cache/depo_ekran")
    depo.mkdir(parents=True, exist_ok=True)

    with RunningServer(depo) as server:
        with sync_playwright() as playwright:
            try:
                browser = launch_browser(playwright)
            except RuntimeError as err:
                print(f"Hata: {err}")
                sys.exit(1)

            context = browser.new_context(viewport=PAGE_SIZE, locale="tr-TR")
            app = AppPage(context.new_page(), server.url)

            # Ekran görüntüleri klasörü.
            output_dir = Path("ekran")
            output_dir.mkdir(exist_ok=True)

            for name, hash_path in SCREENS.items():
                print(f"Alınıyor: {name} ({hash_path})")
                try:
                    app.open(hash_path)
                    app.page.screenshot(path=output_dir / name)
                except Exception as exc:
                    print(f"- {name} alınamadı: {exc}")

            browser.close()


if __name__ == "__main__":
    main()
