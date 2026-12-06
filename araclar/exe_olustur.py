"""Vela.exe'yi oluşturur (PyInstaller): Python ve kütüphaneler programın içinde, kurulum gerekmez.

GitHub'da `.github/workflows/windows-exe.yml` çalıştırır. Elle (Windows'ta, depo kökünden):
    pip install -r requirements.txt -r requirements-exe.txt
    python araclar/exe_olustur.py
Çıktı: dist/Vela.exe. Deneme: dist/Vela.exe --test

Web arayüzünün kullanmadığı ağır paketler (Streamlit, plotly …) programa alınmaz.
"""

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "Vela"
ICON = ROOT / "araclar" / "vela.ico"


def pyinstaller_args() -> list[str]:
    sep = os.pathsep  # --add-data "kaynak<ayraç>hedef": Windows'ta ";" , diğerlerinde ":"
    args = [
        str(ROOT / "src" / "stratlab" / "web" / "masaustu.py"),
        "--name", NAME, "--icon", str(ICON), "--onefile", "--console", "--noconfirm", "--clean",
        "--paths", str(ROOT / "src"),
        "--add-data", f"{ROOT / 'src' / 'stratlab' / 'web' / 'static'}{sep}stratlab/web/static",
        "--add-data", f"{ROOT / 'veri' / 'semboller.csv'}{sep}veri",
        "--distpath", str(ROOT / "dist"), "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build"),
    ]
    # Kayıt sistemleri ve eklentiler içe aktarmayla dolduğu için bu paketlerin bütün modülleri alınır.
    for package in ("stratlab.web", "stratlab.data", "stratlab.indicators", "stratlab.strategies", "uvicorn"):
        args += ["--collect-submodules", package]
    for package in ("certifi", "curl_cffi", "yfinance"):  # sertifikalar ve yerel kütüphaneler
        if importlib.util.find_spec(package):
            args += ["--collect-all", package]
    # stratlab.ui dışarıda bırakılmaz: web uygulaması oradaki ortak modülleri (izleme listeleri, atölye) kullanır.
    # Streamlit ve plotly artık kullanılmıyor (G-107); eski bir kurulumda yüklü kalmışlarsa da programa alınmaz.
    for module in ("streamlit", "plotly", "matplotlib", "tkinter", "pytest", "IPython"):
        args += ["--exclude-module", module]
    return args


def main() -> int:
    import PyInstaller.__main__

    for stream in (sys.stdout, sys.stderr):  # Windows günlüğü (cp1252) Türkçe harfte çökmesin
        stream.reconfigure(errors="replace")

    PyInstaller.__main__.run(pyinstaller_args())
    exe = ROOT / "dist" / (NAME + (".exe" if sys.platform == "win32" else ""))
    print(f"Oluşturuldu: {exe} ({exe.stat().st_size / 1e6:.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
