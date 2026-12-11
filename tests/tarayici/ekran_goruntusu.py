"""Ana ekranın görüntüsünü sahte veriyle alır (G-079). Ajan, arayüz görevlerinde bunu onaylı taslakla karşılaştırır.

İnternete çıkılmaz: sunucu `sunucu.fake_source` ile çalışır, veri geçici bir klasöre yazılır ve sonra silinir.
Görüntü 1440×900, Türkçe ayarlı tarayıcıda alınır (tarayıcı testleriyle aynı).

Kullanım (depo kökünden):
    python tests/tarayici/ekran_goruntusu.py --cikti .ajan/ekran

Sayfada konsol ya da JavaScript hatası görülürse görüntü yine kaydedilir ve hatalar "Sayfada sorun:" diye yazılır.
"""

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))  # paket kurulu değilse de çalışsın

from sayfa import GUIDE_SEEN_SCRIPT, PAGE_SIZE, AppPage, launch_browser  # noqa: E402
from sunucu import RunningServer  # noqa: E402

# Dosya adı → sayfa adresi (# sonrası). Yeni bir ekran eklenince buraya da eklenir.
SCREENS = {
    "ana.png": "",
    "finansallar.png": "#THYAO.IS/finansallar",
}


def capture(out_dir: Path) -> tuple[list[Path], list[str]]:
    """Ekranların görüntülerini `out_dir`'e kaydeder. Döner: (kaydedilen dosyalar, sayfada görülen sorunlar)."""
    from playwright.sync_api import sync_playwright

    out_dir.mkdir(parents=True, exist_ok=True)
    saved, problems = [], []
    with tempfile.TemporaryDirectory() as store, RunningServer(Path(store)) as server, \
            sync_playwright() as playwright:
        browser = launch_browser(playwright)
        try:
            context = browser.new_context(viewport=PAGE_SIZE, locale="tr-TR", device_scale_factor=1)
            context.add_init_script(GUIDE_SEEN_SCRIPT)  # G-181: rehber ekranın önünde durmasın
            for name, address in SCREENS.items():
                # Her ekran yeni sayfada: aynı sayfada sadece # kısmı değişince uygulama yeniden yüklenmez
                # (01.12: finansallar.png grafiği gösteriyordu).
                app = AppPage(context.new_page(), server.url)
                app.open(address)
                app.page.wait_for_timeout(500)  # grafik çizimi ve yazı tipleri otursun
                path = out_dir / name
                app.page.screenshot(path=str(path))
                saved.append(path)
                problems += app.problems
                app.page.close()
            context.close()
        finally:
            browser.close()
    return saved, problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Ana ekranın görüntüsünü sahte veriyle alır.")
    parser.add_argument("--cikti", type=Path, default=ROOT / ".ajan" / "ekran", help="görüntülerin klasörü")
    args = parser.parse_args(argv)
    try:
        saved, problems = capture(args.cikti)
    except Exception as error:  # tarayıcı açılamadı, sayfa yüklenmedi vb.
        print(f"Ekran görüntüsü alınamadı: {error}", file=sys.stderr)
        return 1
    for path in saved:
        print(f"Kaydedildi: {path}")
    for problem in problems:
        print(f"Sayfada sorun: {problem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
