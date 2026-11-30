"""G-079: Ajanın görsel kontrolü için ekran görüntüsü betiği (`ekran_goruntusu.py`).

Betik ayrı bir süreçte çalıştırılır (ajan da böyle çalıştırır); `browser` fixture'ı sadece tarayıcı yoksa testi
atlamak (ya da `STRATLAB_TARAYICI_ZORUNLU=1` ise hata vermek) için kullanılır.
"""

import struct
import subprocess
import sys
from pathlib import Path

from sayfa import PAGE_SIZE

SCRIPT = Path(__file__).with_name("ekran_goruntusu.py")


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "PNG değil"
    return struct.unpack(">II", data[16:24])


def test_script_saves_main_screen_png(browser, tmp_path):
    out = tmp_path / "ekran"
    proc = subprocess.run([sys.executable, str(SCRIPT), "--cikti", str(out)], capture_output=True, text=True,
                          timeout=180, check=False)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    image = out / "ana.png"
    assert image.is_file()
    assert png_size(image) == (PAGE_SIZE["width"], PAGE_SIZE["height"])
    assert image.stat().st_size > 20_000  # boş (tek renk) sayfa değil: grafik ve liste çizilmiş
    assert "sorun" not in proc.stdout.lower(), proc.stdout  # sayfada konsol/JavaScript hatası yok
