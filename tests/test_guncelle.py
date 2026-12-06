"""Açılışta güncelleme (Yağız, 06.12): ZIP ile indirilen kurulum da kendini günceller; sürüm ekranda görünür.

`araclar/guncelle.py`: GitHub'daki ana dalın son sürümüne bakar; farklıysa ZIP'ini indirip dosyaları kurulum
klasörüne yazar. Kullanıcının verisine (izleme listeleri, çizimler, anahtarlar, sonuçlar) dokunmaz; eski sürümde
olup yenisinde olmayan dosyaları siler. İnternet yoksa mevcut sürümle devam eder. Testler ağa çıkmaz.
"""

import importlib.util
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def guncelle():
    spec = importlib.util.spec_from_file_location("guncelle", ROOT / "araclar" / "guncelle.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["guncelle"] = module
    spec.loader.exec_module(module)
    return module


def make_zip(sha, files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in files.items():
            archive.writestr(f"strateji-lab-{sha}/{name}", text)
    return buffer.getvalue()


class GitHub:
    def __init__(self, sha, files, date="2026-12-06T20:00:00Z"):
        self.sha, self.files, self.date, self.downloads = sha, files, date, 0

    def json(self, url):
        assert url == "https://api.github.com/repos/yagiz-demir1/strateji-lab/commits/main"
        return {"sha": self.sha, "commit": {"committer": {"date": self.date}}}

    def bytes(self, url):
        assert url == f"https://codeload.github.com/yagiz-demir1/strateji-lab/zip/{self.sha}"
        self.downloads += 1
        return make_zip(self.sha, self.files)


def install(tmp_path, files):
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def test_first_run_installs_the_latest_version_and_keeps_user_data(tmp_path, guncelle):
    install(tmp_path, {"kur.bat": "eski", "veri/izleme_listeleri.json": "{benim}", "anahtarlar.env": "GEMINI=x",
                       "results/sonuclar.sqlite": "db"})
    github = GitHub("a" * 40, {"kur.bat": "yeni", "src/yeni.py": "print(1)", "veri/izleme_listeleri.json": "{depo}"})
    result = guncelle.update(tmp_path, github.json, github.bytes)
    assert result["updated"] is True and result["sha"] == "a" * 40
    assert (tmp_path / "kur.bat").read_text(encoding="utf-8") == "yeni"
    assert (tmp_path / "src" / "yeni.py").is_file()
    assert (tmp_path / "veri" / "izleme_listeleri.json").read_text(encoding="utf-8") == "{benim}"  # kullanıcının
    assert (tmp_path / "anahtarlar.env").read_text(encoding="utf-8") == "GEMINI=x"
    assert (tmp_path / "results" / "sonuclar.sqlite").read_text(encoding="utf-8") == "db"
    version = guncelle.installed_version(tmp_path)
    assert version["sha"] == "a" * 40 and version["date"] == "2026-12-06" and version["source"] == "zip"


def test_same_version_downloads_nothing(tmp_path, guncelle):
    github = GitHub("b" * 40, {"kur.bat": "x"})
    guncelle.update(tmp_path, github.json, github.bytes)
    result = guncelle.update(tmp_path, github.json, github.bytes)
    assert result["updated"] is False and github.downloads == 1


def test_files_removed_from_the_project_are_removed_on_update(tmp_path, guncelle):
    first = GitHub("c" * 40, {"kur.bat": "x", "baslat.bat": "eski ikinci kurulum"})
    guncelle.update(tmp_path, first.json, first.bytes)
    (tmp_path / "kendi_notum.txt").write_text("benim", encoding="utf-8")
    second = GitHub("d" * 40, {"kur.bat": "y"})
    guncelle.update(tmp_path, second.json, second.bytes)
    assert not (tmp_path / "baslat.bat").exists()
    assert (tmp_path / "kendi_notum.txt").is_file()  # projenin dosyası olmayan hiçbir şey silinmez


def test_no_internet_keeps_the_current_version(tmp_path, guncelle):
    install(tmp_path, {"kur.bat": "eski"})

    def offline(url):
        raise OSError("ağ yok")

    result = guncelle.update(tmp_path, offline, offline)
    assert result["updated"] is False and "ağ yok" in result["error"]
    assert (tmp_path / "kur.bat").read_text(encoding="utf-8") == "eski"


def test_unsafe_paths_in_the_archive_are_refused(tmp_path, guncelle):
    github = GitHub("e" * 40, {"../disari.txt": "kötü", "kur.bat": "x"})
    result = guncelle.update(tmp_path / "kurulum", github.json, github.bytes)
    assert result["updated"] is False and "güvensiz" in result["error"]
    assert not (tmp_path / "disari.txt").exists()


def test_git_installs_are_left_to_git(tmp_path, guncelle):
    (tmp_path / ".git").mkdir()
    github = GitHub("f" * 40, {"kur.bat": "x"})
    result = guncelle.update(tmp_path, github.json, github.bytes)
    assert result["updated"] is False and github.downloads == 0 and result["source"] == "git"


def test_launcher_runs_the_updater_before_installing_packages():
    text = (ROOT / "araclar" / "baslat.ps1").read_text(encoding="utf-8-sig")
    assert "araclar\\guncelle.py" in text
    assert text.index("araclar\\guncelle.py") < text.index("# 4. Paketler")


def test_app_shows_the_installed_version(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from stratlab.web.app import create_app

    monkeypatch.setenv("STRATLAB_KURULUM_DIR", str(tmp_path))
    (tmp_path / ".cache").mkdir()
    (tmp_path / ".cache" / "surum.json").write_text(json.dumps(
        {"sha": "1234567890abcdef", "date": "2026-12-06", "source": "zip", "files": []}), encoding="utf-8")
    client = TestClient(create_app(store_root=tmp_path / "depo"))
    assert client.get("/api/surum").json() == {"sha": "1234567", "date": "2026-12-06", "source": "zip"}
    html = (ROOT / "src" / "stratlab" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    assert 'id="surum"' in html
