"""Görünen ad Adiutorius, 2. parça (G-414): Windows programı, kısayol, kurulum, veri ve yedek klasörü.

Geçiş: kurulu eski `Programs\\Vela\\Vela.exe` güncellemeyi GitHub sürümündeki `Vela.exe` adlı dosyada arar. Sürüm bu
yüzden bir süre `Vela.exe` kopyasını da taşır. Eski konumdan açılan yeni program kendini
`Programs\\Adiutorius\\Adiutorius.exe`'ye kurar, `Adiutorius` kısayolunu ekler, `Vela` kısayolunu siler; veri klasörü
`%LOCALAPPDATA%\\Vela` → `Adiutorius` taşınır. Hiçbir aşamada kullanıcı verisi silinmez.
"""

import importlib.util
import struct
import sys
from pathlib import Path

from vela.web import backup, masaustu
from vela.web import masaustu_guncelle as mg

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "windows-exe.yml"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, module)
    spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


def test_windows_program_is_adiutorius_exe():
    builder = _load("exe_olustur", ROOT / "araclar" / "exe_olustur.py")
    args = builder.pyinstaller_args()
    assert args[args.index("--name") + 1] == "Adiutorius"
    assert args[args.index("--icon") + 1].endswith("vela.ico")


def test_splash_image_shows_the_new_name():
    data = (ROOT / "araclar" / "vela_acilis.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (420, 280)
    builder = _load("exe_olustur", ROOT / "araclar" / "exe_olustur.py")
    assert "ADIUTORIUS" in builder.SPLASH_TEXT


def test_installs_to_programs_adiutorius(tmp_path):
    assert mg.EXE_NAME == "Adiutorius.exe"
    target = mg.install_target({"LOCALAPPDATA": str(tmp_path)})
    assert target == tmp_path / "Programs" / "Adiutorius" / "Adiutorius.exe"


def test_update_downloads_the_adiutorius_file_not_the_transition_copy():
    release = {"tag_name": "v2", "published_at": "2026-12-12T10:00:00Z", "assets": [
        {"name": "Vela.exe", "browser_download_url": "https://x/Vela.exe", "size": 5},
        {"name": "Adiutorius.exe", "browser_download_url": "https://x/Adiutorius.exe", "size": 7}]}
    found = mg.check_for_update("v1", lambda url: release, "2026-12-11T10:00:00Z")
    assert found == {"tag": "v2", "url": "https://x/Adiutorius.exe", "size": 7}


def test_old_vela_exe_finds_the_transition_copy_in_the_release():
    """Kurulu eski programlar sadece `Vela.exe`'yi tanır: sürüm iki dosyayı da yayımlamalı."""
    workflow = WORKFLOW.read_text(encoding="utf-8")
    release = workflow.split("gh release create", 1)[1].split("\n      - ", 1)[0]
    assert "dist\\Adiutorius.exe" in release and "dist\\Vela.exe" in release
    assert "Copy-Item dist\\Adiutorius.exe dist\\Vela.exe" in workflow
    assert "Adiutorius.exe -ArgumentList '--test'" in workflow
    assert "Programs\\Adiutorius\\Adiutorius.exe" in workflow


def test_shortcut_is_adiutorius_and_old_vela_shortcut_is_removed():
    script = mg.shortcut_command(Path(r"C:\LA\Programs\Adiutorius\Adiutorius.exe"))[-1]
    assert "Adiutorius.lnk" in script and "$l.Description = 'Adiutorius'" in script
    assert "Remove-Item" in script and "'Vela.lnk'" in script
    assert script.index("'Vela.lnk'") < script.index("Adiutorius.lnk")


def test_old_install_folder_is_removed_once_running_from_the_new_place(tmp_path):
    env = {"LOCALAPPDATA": str(tmp_path)}
    old = tmp_path / "Programs" / "Vela"
    old.mkdir(parents=True)
    (old / "Vela.exe").write_bytes(b"eski")
    (old / "Vela.eski.exe").write_bytes(b"daha eski")
    current = mg.install_target(env)
    assert mg.remove_old_install(env, current) is True
    assert not old.exists()


def test_old_install_folder_is_kept_while_running_from_it(tmp_path):
    env = {"LOCALAPPDATA": str(tmp_path)}
    old = tmp_path / "Programs" / "Vela"
    old.mkdir(parents=True)
    (old / "Vela.exe").write_bytes(b"eski")
    assert mg.remove_old_install(env, old / "Vela.exe") is False
    assert (old / "Vela.exe").exists()


def test_old_install_folder_with_unknown_files_is_not_deleted(tmp_path):
    env = {"LOCALAPPDATA": str(tmp_path)}
    old = tmp_path / "Programs" / "Vela"
    old.mkdir(parents=True)
    (old / "Vela.exe").write_bytes(b"eski")
    (old / "notlarim.txt").write_text("kullanıcının dosyası", encoding="utf-8")
    assert mg.remove_old_install(env, mg.install_target(env)) is False
    assert (old / "notlarim.txt").exists() and not (old / "Vela.exe").exists()


def test_data_folder_is_adiutorius(tmp_path):
    assert masaustu.data_dir({"LOCALAPPDATA": str(tmp_path)}) == tmp_path / "Adiutorius"


def test_vela_data_moves_to_adiutorius(tmp_path):
    env = {"LOCALAPPDATA": str(tmp_path)}
    old = tmp_path / "Vela"
    (old / "depo").mkdir(parents=True)
    (old / "depo" / "sonuclar.sqlite").write_bytes(b"db")
    (old / "anahtarlar.env").write_text("GEMINI=x\n", encoding="utf-8")
    assert masaustu.move_old_data(env) is True
    new = tmp_path / "Adiutorius"
    assert (new / "depo" / "sonuclar.sqlite").read_bytes() == b"db"
    assert (new / "anahtarlar.env").read_text(encoding="utf-8") == "GEMINI=x\n"
    assert not old.exists()


def test_vela_data_is_merged_when_the_new_folder_already_has_a_log(tmp_path):
    """Günlük dosyası ya da kaynak kurulumun yer notu yeni klasörü önce açmış olabilir: veri yine taşınır."""
    env = {"LOCALAPPDATA": str(tmp_path)}
    old, new = tmp_path / "Vela", tmp_path / "Adiutorius"
    (old / "veri").mkdir(parents=True)
    (old / "veri" / "izleme_listeleri.json").write_text("[1]", encoding="utf-8")
    (old / "vela_gunluk.txt").write_text("eski günlük", encoding="utf-8")
    new.mkdir()
    (new / "vela_gunluk.txt").write_text("yeni günlük", encoding="utf-8")
    assert masaustu.move_old_data(env) is True
    assert (new / "veri" / "izleme_listeleri.json").read_text(encoding="utf-8") == "[1]"
    assert (new / "vela_gunluk.txt").read_text(encoding="utf-8") == "yeni günlük"  # yenisinin üzerine yazılmaz
    assert (old / "vela_gunluk.txt").read_text(encoding="utf-8") == "eski günlük"  # çakışan eski dosya silinmez
    assert not (old / "veri").exists()


def test_folders_on_both_sides_are_merged_inside(tmp_path):
    env = {"LOCALAPPDATA": str(tmp_path)}
    old, new = tmp_path / "Vela", tmp_path / "Adiutorius"
    (old / "veri" / "stratejiler").mkdir(parents=True)
    (old / "veri" / "stratejiler" / "a.json").write_text("{}", encoding="utf-8")
    (new / "veri").mkdir(parents=True)
    (new / "veri" / "kaynak.txt").write_text("x", encoding="utf-8")
    assert masaustu.move_old_data(env) is True
    assert (new / "veri" / "stratejiler" / "a.json").exists() and (new / "veri" / "kaynak.txt").exists()
    assert not old.exists()


def test_oldest_stratejilab_data_also_moves(tmp_path):
    env = {"LOCALAPPDATA": str(tmp_path)}
    (tmp_path / "StratejiLab" / "depo").mkdir(parents=True)
    (tmp_path / "StratejiLab" / "depo" / "x.txt").write_text("veri", encoding="utf-8")
    assert masaustu.move_old_data(env) is True
    assert (tmp_path / "Adiutorius" / "depo" / "x.txt").read_text(encoding="utf-8") == "veri"


def test_nothing_to_move_returns_false(tmp_path):
    assert masaustu.move_old_data({"LOCALAPPDATA": str(tmp_path)}) is False


def test_data_moves_before_the_log_file_is_opened(monkeypatch):
    calls = []
    monkeypatch.setattr(masaustu, "move_old_data", lambda *a, **k: calls.append("tasi") or False)
    monkeypatch.setattr(masaustu, "_log_to_file_when_windowed", lambda: calls.append("gunluk"))
    monkeypatch.setattr(masaustu, "main", lambda *a, **k: calls.append("main") or 0)
    assert masaustu.run() == 0
    assert calls[:2] == ["tasi", "gunluk"]


def test_backup_folder_is_renamed_once(tmp_path, monkeypatch):
    monkeypatch.delenv("VELA_YEDEK_DIR", raising=False)
    monkeypatch.setattr(backup, "_documents", lambda: tmp_path)
    (tmp_path / "Vela yedekleri").mkdir()
    (tmp_path / "Vela yedekleri" / "yedek.zip").write_bytes(b"zip")
    assert backup.backup_dir() == tmp_path / "Adiutorius yedekleri"
    assert (tmp_path / "Adiutorius yedekleri" / "yedek.zip").read_bytes() == b"zip"


def test_source_install_scripts_use_the_new_name():
    shortcuts = (ROOT / "araclar" / "kisayol_olustur.ps1").read_text(encoding="utf-8-sig")
    calls = [line for line in shortcuts.splitlines() if line.startswith("New-Kisayol ")]
    assert len(calls) == 1 and calls[0].startswith('New-Kisayol "Adiutorius"')
    olds = shortcuts.split("foreach ($eskiAd in @(", 1)[1].split("))", 1)[0]
    assert '"Vela"' in olds
    launcher = (ROOT / "araclar" / "baslat.ps1").read_text(encoding="utf-8-sig")
    assert 'Join-Path $env:LOCALAPPDATA "Adiutorius"' in launcher
    uninstaller = _load("kaldir", ROOT / "araclar" / "kaldir.py")
    assert "Adiutorius.lnk" in uninstaller.SHORTCUT_NAMES and "Vela.lnk" in uninstaller.SHORTCUT_NAMES
    for name in ("araclar/kur.ps1", "araclar/windows_benioku.txt"):
        text = (ROOT / name).read_text(encoding="utf-8-sig")
        assert "Adiutorius" in text and "Vela.exe" not in text.replace("eski Vela.exe", ""), name
