"""Adiutorius'u (eski adlarıyla Vela, Strateji Laboratuvarı) bilgisayardan kaldırır (Windows'ta `kaldir.bat` çalıştırır).

Silinenler (önce liste gösterilir, "SIL" yazılmadan hiçbir şey silinmez):
  1. Çalışıyorsa arayüz sunucuları kapatılır: 8000'deki web arayüzü ve (eski kurulumdan açık kaldıysa) 8501'deki
     Streamlit ekranı. Streamlit ekranı 05.12.2026'da kaldırıldı (G-107).
  2. Python'daki `vela` paket kaydı (`pip uninstall vela`).
     İsteğe bağlı: requirements.txt'deki paketler (pandas, fastapi ...) ve eski sürümün kurduğu streamlit ile plotly.
     Başka programlar kullanıyorsa bozulur;
     bu yüzden ayrıca sorulur, varsayılan "hayır".
  3. Masaüstü kısayolu (`kur.bat`'ın eklediği; eski kurulumdan kalan ikincisi de).
  4. Proje klasörünün tamamı: kod, indirilen fiyatlar (.cache), sonuç veritabanı (results), kaydedilen stratejiler
     ve izleme listeleri (veri), Git geçmişi (.git).

Güvenlik: silinecek klasör gerçekten bu proje mi diye bakılır (pyproject.toml'da `name = "vela"`, kur.bat,
src/vela). Değilse ya da klasör ev klasörü, masaüstü, belgeler, indirilenler ya da bir sürücünün kökü ise
hiçbir şey silinmez.

Sadece standart kütüphane kullanılır (paketler kaldırılırken de çalışsın diye).
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

# Windows'un kısayol aracı (WScript.Shell) dil ayarına göre "ı"yı "i" yapabiliyordu (01.12); eski adlar da aranır.
SHORTCUT_NAMES = (
    "Adiutorius.lnk",  # 12.12'den beri programın adı (G-414)
    "Vela.lnk",  # 06.12–12.12
    "Strateji Laboratuvarı.lnk", "Strateji Laboratuvarı - Sonuçları güncelle.lnk",
    "Strateji Laboratuvari.lnk", "Strateji Laboratuvari - Sonuçlari güncelle.lnk",
)
# Port → komut satırında aranan iz. Başka bir programın sunucusu kapatılmasın diye ikisi birlikte aranır.
SERVERS = {8501: "streamlit", 8000: "vela.web"}
LEGACY_PACKAGES = ("streamlit", "plotly")
CONFIRM_WORD = "SIL"


@dataclass
class Plan:
    root: Path
    shortcuts: list[Path] = field(default_factory=list)
    user_data: list[str] = field(default_factory=list)


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def protected_folders() -> set[Path]:
    home = Path.home()
    return {p.resolve() for p in (home, home / "Desktop", home / "Documents", home / "Downloads",
                                  home / "OneDrive", home / "OneDrive" / "Desktop")}


def check_root(root: Path) -> Path:
    """Klasörün bu proje olduğunu doğrular; değilse ValueError (yanlış klasörü silmemek için)."""
    root = root.resolve()
    pyproject = root / "pyproject.toml"
    is_project = (pyproject.is_file() and 'name = "vela"' in pyproject.read_text(encoding="utf-8")
                  and (root / "kur.bat").is_file() and (root / "src" / "vela").is_dir())
    if not is_project:
        raise ValueError(f"{root} Adiutorius klasörü gibi görünmüyor; hiçbir şey silinmedi.")
    if root.parent == root or root in protected_folders():
        raise ValueError(f"{root} korunan bir klasör (sürücü kökü, ev klasörü, masaüstü ...); hiçbir şey silinmedi.")
    return root


def desktop_folder(runner: Callable = subprocess.run, windows: bool | None = None) -> Path:
    """Masaüstü klasörü. Windows'ta OneDrive'a taşınmış olabileceği için sistemden sorulur."""
    windows = os.name == "nt" if windows is None else windows
    if windows:
        try:
            out = runner(["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"],
                         capture_output=True, text=True, timeout=30)
            path = (out.stdout or "").strip()
            if path:
                return Path(path)
        except (OSError, subprocess.SubprocessError):
            pass
    return Path.home() / "Desktop"


def make_plan(root: Path, desktop: Path) -> Plan:
    plan = Plan(root=check_root(root))
    # Klasördeki gerçek adlar: Windows büyük-küçük harf ayırmadığı için iki ad aynı dosyayı gösterebilir.
    plan.shortcuts = sorted(p for p in desktop.iterdir() if p.name in SHORTCUT_NAMES) if desktop.is_dir() else []
    cards = list((root / "veri" / "stratejiler").glob("*.json")) if (root / "veri" / "stratejiler").is_dir() else []
    if cards:
        plan.user_data.append(f"{len(cards)} kayıtlı strateji kartı (veri/stratejiler)")
    if (root / "veri" / "izleme_listeleri.json").is_file():
        plan.user_data.append("izleme listeleri (veri/izleme_listeleri.json)")
    databases = list((root / "results").glob("*.sqlite")) if (root / "results").is_dir() else []
    if databases:
        plan.user_data.append(f"{len(databases)} sonuç veritabanı (results), deneme geçmişi dahil")
    if (root / ".cache").is_dir():
        plan.user_data.append("indirilen fiyatlar ve veri deposu (.cache)")
    return plan


def stop_server(runner: Callable = subprocess.run, windows: bool | None = None) -> str | None:
    """Arayüz sunucularını (8501 Streamlit, 8000 web) kapatır (sadece Windows). Döner: yapılanın kısa açıklaması."""
    windows = os.name == "nt" if windows is None else windows
    if not windows:
        return None
    script = "; ".join(
        f"$c = Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue; "
        "foreach ($x in $c) { $p = Get-CimInstance Win32_Process -Filter \"ProcessId=$($x.OwningProcess)\"; "
        f"if ($p.CommandLine -like '*{mark}*') {{ Stop-Process -Id $x.OwningProcess -Force; 'kapatildi' }} }}"
        for port, mark in SERVERS.items())
    try:
        out = runner(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return "Arayüz sunucusu kontrol edilemedi (açıksa pencereyi kapatın)."
    return "Açık arayüz kapatıldı." if "kapatildi" in (out.stdout or "") else None


def pip_commands(python: str, root: Path, with_dependencies: bool) -> list[list[str]]:
    commands = [[python, "-m", "pip", "uninstall", "-y", "vela", "stratlab"]]  # stratlab: 06.12'ye kadarki paket adı
    if with_dependencies and (root / "requirements.txt").is_file():
        commands.append([python, "-m", "pip", "uninstall", "-y", "-r", str(root / "requirements.txt")])
        # Eski sürümler bu paketleri de kuruyordu (G-107'de requirements.txt'den çıktı); yüklü değilse pip sadece uyarır.
        commands.append([python, "-m", "pip", "uninstall", "-y", *LEGACY_PACKAGES])
    return commands


def remove_tree(path: Path, attempts: int = 10, wait: float = 1.0) -> None:
    """Klasörü siler; salt okunur dosyaları (ör. .git) yazılabilir yapar, kilitliyse birkaç kez dener."""
    def make_writable(func, target, _exc):
        os.chmod(target, stat.S_IWRITE | stat.S_IREAD)
        func(target)

    for attempt in range(1, attempts + 1):
        try:
            if sys.version_info >= (3, 12):
                shutil.rmtree(path, onexc=make_writable)
            else:  # pragma: no cover - eski Python
                shutil.rmtree(path, onerror=make_writable)
            return
        except FileNotFoundError:
            return
        except OSError:
            if attempt == attempts:
                raise
            time.sleep(wait)  # açık bir pencere ya da tarayıcı dosyayı tutuyor olabilir


def main(argv: list[str] | None = None, input_fn: Callable[[str], str] = input,
         runner: Callable = subprocess.run, root: Path | None = None, desktop: Path | None = None,
         python: str = sys.executable, windows: bool | None = None) -> int:
    root = root or project_root()
    try:
        plan = make_plan(root, desktop or desktop_folder(runner, windows))
    except ValueError as err:
        print(err)
        input_fn("Kapatmak için Enter'a basın.")
        return 1

    print("Adiutorius bilgisayardan kaldırılacak. Silinecekler:\n")
    print(f"  - Proje klasörünün tamamı: {plan.root}")
    for item in plan.user_data:
        print(f"      içinde: {item}")
    for shortcut in plan.shortcuts:
        print(f"  - Masaüstü kısayolu: {shortcut.name}")
    print("  - Python'daki 'vela' paket kaydı")
    print("\nBu işlem geri alınamaz. Kaydettiğin stratejiler ve sonuçlar da silinir;"
          " saklamak istediklerini önce başka bir klasöre kopyala.")
    if input_fn(f"\nHepsini silmek için {CONFIRM_WORD} yazıp Enter'a basın (vazgeçmek için sadece Enter): ").strip() != CONFIRM_WORD:
        print("Vazgeçildi; hiçbir şey silinmedi.")
        input_fn("Kapatmak için Enter'a basın.")
        return 0
    with_deps = input_fn("Kurulan Python paketleri de (pandas, fastapi ...) kaldırılsın mı? Başka programların kullandığı "
                         "paketler varsa onlar bozulur. (E/H, varsayılan H): ").strip().lower() in ("e", "evet")

    os.chdir(Path.home())  # klasör silinebilsin diye içinden çık
    note = stop_server(runner, windows)
    if note:
        print(note)
        time.sleep(1)
    for command in pip_commands(python, plan.root, with_deps):
        result = runner(command, capture_output=True, text=True)
        print(("Kaldırıldı: " if result.returncode == 0 else "Kaldırılamadı (önemli değil): ") + " ".join(command[4:]))
    for shortcut in plan.shortcuts:
        shortcut.unlink(missing_ok=True)
        print(f"Silindi: {shortcut.name}")
    try:
        remove_tree(plan.root)
    except OSError as err:
        print(f"Klasör tamamen silinemedi ({err}). Açık pencereleri kapatıp {plan.root} klasörünü elle silin.")
        input_fn("Kapatmak için Enter'a basın.")
        return 1
    print(f"Silindi: {plan.root}\n\nAdiutorius kaldırıldı.")
    input_fn("Kapatmak için Enter'a basın.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
