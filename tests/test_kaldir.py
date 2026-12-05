"""Kaldırıcı (araclar/kaldir.py) testleri: geçici klasörde sahte proje kurulup silinir (Claude, 29.11)."""

import importlib.util
import stat
import subprocess
import sys
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("kaldir", Path(__file__).resolve().parents[1] / "araclar" / "kaldir.py")
kaldir = importlib.util.module_from_spec(SPEC)
sys.modules["kaldir"] = kaldir  # dataclass için gerekli
SPEC.loader.exec_module(kaldir)


def fake_project(base: Path) -> Path:
    root = base / "strateji-lab"
    (root / "src" / "stratlab").mkdir(parents=True)
    (root / "pyproject.toml").write_text('[project]\nname = "stratlab"\n', encoding="utf-8")
    (root / "baslat.bat").write_text("@echo off\n", encoding="utf-8")
    (root / "requirements.txt").write_text("pandas\n", encoding="utf-8")
    (root / "veri" / "stratejiler").mkdir(parents=True)
    (root / "veri" / "stratejiler" / "rsi_dip.json").write_text("{}", encoding="utf-8")
    (root / "results").mkdir()
    (root / "results" / "sonuclar.sqlite").write_bytes(b"x")
    git_object = root / ".git" / "objects" / "ab" / "cdef"
    git_object.parent.mkdir(parents=True)
    git_object.write_bytes(b"x")
    git_object.chmod(stat.S_IREAD)  # Git nesneleri salt okunur
    return root


def fake_desktop(base: Path) -> Path:
    desktop = base / "Desktop"
    desktop.mkdir()
    for name in kaldir.SHORTCUT_NAMES:
        (desktop / name).write_text("lnk", encoding="utf-8")
    (desktop / "baska_dosya.txt").write_text("dokunma", encoding="utf-8")
    return desktop


class Recorder:
    def __init__(self):
        self.commands = []

    def __call__(self, command, **kwargs):
        self.commands.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")


def answers(*values):
    values = list(values)
    return lambda prompt: values.pop(0) if values else ""


@pytest.fixture(autouse=True)
def stay_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "ev"))
    (tmp_path / "ev").mkdir()
    monkeypatch.chdir(tmp_path)  # main() ev klasörüne geçer; test bitince çalışma klasörü geri gelir


def test_uninstall_removes_project_shortcuts_and_package(tmp_path):
    root, desktop, runner = fake_project(tmp_path), fake_desktop(tmp_path), Recorder()
    code = kaldir.main(input_fn=answers("SIL", "H", ""), runner=runner, root=root, desktop=desktop,
                       python="python", windows=False)
    assert code == 0
    assert not root.exists()
    assert [p.name for p in desktop.iterdir()] == ["baska_dosya.txt"]  # sadece kendi kısayollarımız silinir
    assert runner.commands == [["python", "-m", "pip", "uninstall", "-y", "stratlab"]]


def test_dependencies_removed_only_when_asked(tmp_path):
    root, desktop, runner = fake_project(tmp_path), fake_desktop(tmp_path), Recorder()
    kaldir.main(input_fn=answers("SIL", "E", ""), runner=runner, root=root, desktop=desktop, python="python",
                windows=False)
    assert runner.commands[1][:6] == ["python", "-m", "pip", "uninstall", "-y", "-r"]
    assert runner.commands[1][6].endswith("requirements.txt")
    # Eski sürümün kurduğu paketler de kaldırılır (G-107: Streamlit arayüzü ve plotly artık requirements.txt'de yok).
    assert runner.commands[2] == ["python", "-m", "pip", "uninstall", "-y", "streamlit", "plotly"]


@pytest.mark.parametrize("answer", ["", "sil", "evet", "H"])
def test_nothing_deleted_without_exact_confirmation(answer, tmp_path):
    root, desktop, runner = fake_project(tmp_path), fake_desktop(tmp_path), Recorder()
    assert kaldir.main(input_fn=answers(answer, ""), runner=runner, root=root, desktop=desktop, windows=False) == 0
    assert root.exists() and len(list(desktop.iterdir())) == len(kaldir.SHORTCUT_NAMES) + 1  # hiçbiri silinmedi
    assert runner.commands == []


def test_refuses_folders_that_are_not_this_project(tmp_path):
    other = tmp_path / "baska"
    (other / "src").mkdir(parents=True)
    (other / "pyproject.toml").write_text('[project]\nname = "baska"\n', encoding="utf-8")
    runner = Recorder()
    assert kaldir.main(input_fn=answers("SIL", "E", ""), runner=runner, root=other, desktop=tmp_path,
                       windows=False) == 1
    assert other.exists() and runner.commands == []
    with pytest.raises(ValueError):
        kaldir.check_root(Path(tmp_path.anchor))  # sürücü kökü


def test_refuses_home_folder_even_if_it_looks_like_the_project(tmp_path, monkeypatch):
    home = fake_project(tmp_path)
    monkeypatch.setattr(kaldir.Path, "home", classmethod(lambda cls: home))
    with pytest.raises(ValueError, match="korunan"):
        kaldir.check_root(home)


def test_plan_lists_user_data(tmp_path):
    plan = kaldir.make_plan(fake_project(tmp_path), fake_desktop(tmp_path))
    text = " ".join(plan.user_data)
    assert "1 kayıtlı strateji kartı" in text and "sonuç veritabanı" in text
    assert sorted(p.name for p in plan.shortcuts) == sorted(kaldir.SHORTCUT_NAMES)


def test_stop_server_only_on_windows():
    runner = Recorder()
    assert kaldir.stop_server(runner, windows=False) is None and runner.commands == []
    kaldir.stop_server(runner, windows=True)
    assert runner.commands[0][0] == "powershell" and "8501" in runner.commands[0][-1]
    # Yeni web arayüzü (8000, stratlab.web) de kapatılır; açık kalan süreç klasörün silinmesini engeller.
    assert "8000" in runner.commands[0][-1] and "stratlab.web" in runner.commands[0][-1]


def test_bat_file_runs_the_uninstaller_from_outside_the_folder():
    bat = (Path(__file__).resolve().parents[1] / "kaldir.bat").read_bytes()
    assert b"\r\n" in bat  # Windows satır sonları
    text = bat.decode("ascii")
    assert 'cd /d "%TEMP%"' in text and "araclar\\kaldir.py" in text
    assert text.index('cd /d "%TEMP%"') < text.index("py -%%V")
