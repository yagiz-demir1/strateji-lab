"""Masaüstü başlatıcısı: Windows programı `Vela.exe` bunu çalıştırır (kaynak koddan da çalışır).

Python kurmaya gerek yok: program Python'u ve bütün kütüphaneleri içinde taşır (PyInstaller,
`.github/workflows/windows-exe.yml`). Çift tıklayınca:
1. Veri klasörünü hazırlar: `%LOCALAPPDATA%\\Vela` (eski adı StratejiLab: varsa taşınır) (fiyatlar, finansal tablolar, izleme listeleri).
   Programın yeni sürümü indirilse de veriler burada kalır.
2. Program zaten açıksa sadece tarayıcıyı açar; değilse 8000–8010 arasında boş bir port bulur.
3. Sunucuyu başlatır ve Chrome'da (yoksa Edge'de) uygulama penceresi olarak açar.
   Fiyatlar ilk açılışta Yahoo'dan indirilir (internet gerekir).
Siyah pencere kapatılınca program da kapanır.

Sunucu sadece 127.0.0.1'i dinler: aynı ağdaki başka bir cihaz bağlanamaz.
`--test`: sunucuyu başlatır, ana sayfayı ve sembol listesini dener, kapanır (GitHub'daki derlemede kullanılır).
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import ntpath
import os
import socket
import subprocess
import sys
import threading
import traceback
import time
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Callable, Iterable, MutableMapping

APP_NAME = "Vela"
OLD_APP_NAME = "StratejiLab"  # 06.12'ye kadarki ad; veri klasörü bir kez taşınır
HOST = "127.0.0.1"
PORTS = range(8000, 8011)
# Yerel sunucuya giden istekler sistemdeki proxy ayarından geçmesin.
_LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))
# baslat.ps1 ile aynı sıra: Chrome, sonra Edge (Windows 10/11'de hep var).
_WINDOWS_BROWSERS = (
    ("ProgramFiles", "Google", "Chrome", "Application", "chrome.exe"),
    ("ProgramFiles(x86)", "Google", "Chrome", "Application", "chrome.exe"),
    ("LOCALAPPDATA", "Google", "Chrome", "Application", "chrome.exe"),
    ("ProgramFiles(x86)", "Microsoft", "Edge", "Application", "msedge.exe"),
    ("ProgramFiles", "Microsoft", "Edge", "Application", "msedge.exe"),
)


def data_dir(env: MutableMapping[str, str] | None = None, home: Path | None = None) -> Path:
    """Verilerin klasörü: Windows'ta %LOCALAPPDATA%\\Vela, diğerlerinde ~/.local/share/Vela."""
    return _data_base(env, home) / APP_NAME


def _data_base(env: MutableMapping[str, str] | None, home: Path | None) -> Path:
    env = os.environ if env is None else env
    base = env.get("LOCALAPPDATA")
    return Path(base) if base else (home or Path.home()) / ".local" / "share"


def move_old_data(env: MutableMapping[str, str] | None = None, home: Path | None = None) -> bool:
    """Eski adlı veri klasörünü (StratejiLab) yeni ada taşır. Vela klasörü zaten varsa hiçbir şeye dokunmaz."""
    base = _data_base(env, home)
    old, new = base / OLD_APP_NAME, base / APP_NAME
    if not old.is_dir() or new.exists():
        return False
    old.rename(new)
    return True


def bundle_dir() -> Path | None:
    """Paketlenmiş programın dosyaları (PyInstaller açar); kaynak koddan çalışırken None."""
    base = getattr(sys, "_MEIPASS", None)
    return Path(base) if getattr(sys, "frozen", False) and base else None


def prepare_environment(data: Path, bundle: Path | None, env: MutableMapping[str, str] | None = None) -> None:
    """Uygulamanın yazdığı her şeyi veri klasörüne yönlendirir. Kullanıcının kendi ayarları korunur."""
    env = os.environ if env is None else env
    data.mkdir(parents=True, exist_ok=True)
    os.chdir(data)  # göreli yollar: .cache/finansallar, veri/izleme_listeleri.json …
    env.setdefault("STRATLAB_DEPO_DIR", str(data / "depo"))
    env.setdefault("STRATLAB_CACHE_DIR", str(data / "fiyatlar"))
    if bundle is not None:
        env.setdefault("STRATLAB_SEMBOL_DOSYASI", str(bundle / "veri" / "semboller.csv"))


def is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((HOST, port))
        except OSError:
            return False
    return True


def is_ours(port: int) -> bool:
    """Bu portta Vela mı çalışıyor? (sembol listesi JSON liste döndürüyorsa)"""
    try:
        with _LOCAL.open(f"http://{HOST}:{port}/api/symbols", timeout=1) as response:
            return response.status == 200 and isinstance(json.loads(response.read()), list)
    except Exception:
        return False


def choose_port(ports: Iterable[int], is_free: Callable[[int], bool] = is_free,
                is_ours: Callable[[int], bool] = is_ours) -> tuple[int, bool]:
    """Döner: (port, zaten çalışıyor mu). Önce açık bir kopya aranır, sonra ilk boş port."""
    ports = list(ports)
    for port in ports:
        if is_ours(port):
            return port, True
    for port in ports:
        if is_free(port):
            return port, False
    raise RuntimeError(f"{ports[0]}–{ports[-1]} arasında boş port yok; başka bir program kullanıyor olabilir.")


def wait_until_up(url: str, timeout: float = 60) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            with _LOCAL.open(url, timeout=2) as response:
                if response.status == 200:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def self_test(url: str, live_symbol: str | None = None) -> bool:
    """Ana sayfa, sayfanın kodu ve stili, sembol listesi geliyor mu? live_symbol: gerçek mumlar da gelsin mi?"""
    try:
        with _LOCAL.open(url, timeout=10) as response:
            page = response.read().decode("utf-8", errors="replace")
        for asset in ("static/js/app.js", "static/css/app.css"):
            with _LOCAL.open(url + asset, timeout=10) as response:
                response.read()
        with _LOCAL.open(url + "api/symbols", timeout=10) as response:
            symbols = json.loads(response.read())
        candles = None
        if live_symbol:
            query = urllib.parse.urlencode({"symbol": live_symbol})
            with _LOCAL.open(f"{url}api/candles?{query}", timeout=120) as response:
                candles = len(json.loads(response.read())["candles"])
    except Exception as error:
        print(f"TEST: istek başarısız: {error}")
        return False
    has_chart = 'id="grafik"' in page
    print(f"TEST: sayfa {'var' if has_chart else 'YOK'}, js+css var, {len(symbols)} sembol")
    if live_symbol:
        print(f"TEST: {live_symbol} için {candles} günlük mum")
    return has_chart and len(symbols) >= 100 and (not live_symbol or candles >= 100)


def app_window_command(url: str, platform: str = sys.platform, env: MutableMapping[str, str] | None = None,
                       exists: Callable[[str], bool] = os.path.exists) -> list[str] | None:
    """Windows'ta Chrome/Edge'i adres çubuğu olmayan uygulama penceresi olarak açan komut; yoksa None."""
    if platform != "win32":
        return None
    env = os.environ if env is None else env
    for base, *parts in _WINDOWS_BROWSERS:
        if env.get(base):
            path = ntpath.join(env[base], *parts)
            if exists(path):
                return [path, f"--app={url}"]
    return None


def open_window(url: str) -> None:
    command = app_window_command(url)
    try:
        if command:
            subprocess.Popen(command)
            return
    except OSError:
        pass
    webbrowser.open(url)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Vela masaüstü başlatıcısı")
    parser.add_argument("--test", action="store_true", help="sunucuyu başlat, dene ve kapat")
    parser.add_argument("--canli", metavar="SEMBOL", help="--test ile: bu sembolün gerçek fiyatlarını da indir")
    parser.add_argument("--tarayici-acma", action="store_true", help="tarayıcıyı kendiliğinden açma")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # Windows konsolu/CI günlüğü Türkçe harfte çökmesin
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    if move_old_data():
        print("Eski veri klasörü (StratejiLab) Vela adıyla taşındı.")
    data = data_dir()
    prepare_environment(data, bundle_dir())
    port, running = choose_port(PORTS)
    url = f"http://{HOST}:{port}/"
    if running and not args.test:
        print(f"Vela zaten açık: {url}")
        open_window(url)
        return 0

    import uvicorn  # ağır içe aktarmalar burada: "zaten açık" durumunda pencere hemen kapansın

    from stratlab.web.app import create_app

    server = uvicorn.Server(uvicorn.Config(create_app(), host=HOST, port=port, log_level="warning"))
    if args.test:
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        ok = wait_until_up(url + "api/symbols") and self_test(url, args.canli)
        server.should_exit = True
        thread.join(15)
        print("TEST: tamam" if ok else "TEST: BAŞARISIZ")
        return 0 if ok else 1

    if not args.tarayici_acma:
        threading.Thread(target=lambda: wait_until_up(url + "api/symbols") and open_window(url),
                         daemon=True).start()
    print("Vela çalışıyor")
    print(f"  Adres: {url}")
    print(f"  Veriler: {data}")
    print("  Kapatmak için bu pencereyi kapatın.")
    server.run()
    return 0


def run() -> int:
    """Çift tıklamayla açılan pencerede hata olursa pencere hemen kapanmasın, hata okunabilsin."""
    multiprocessing.freeze_support()
    try:
        return main()
    except KeyboardInterrupt:
        return 0
    except Exception:
        traceback.print_exc()
        if "--test" not in sys.argv and sys.stdin and sys.stdin.isatty():
            input("\nBir hata oldu. Kapatmak için Enter'a basın…")
        return 1


if __name__ == "__main__":
    sys.exit(run())
