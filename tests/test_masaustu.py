"""Masaüstü başlatıcısı (StratejiLab.exe): veri klasörü, ortam ayarları, port seçimi ve kendi kendini deneme."""

import os
from pathlib import Path

import pytest

from stratlab.web import masaustu


def test_data_folder_is_under_localappdata_on_windows(tmp_path):
    assert masaustu.data_dir({"LOCALAPPDATA": str(tmp_path)}, home=Path("/ev")) == tmp_path / "StratejiLab"
    assert masaustu.data_dir({}, home=tmp_path) == tmp_path / ".local" / "share" / "StratejiLab"


def test_environment_points_every_relative_path_to_the_data_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bundle = tmp_path / "paket"
    (bundle / "veri").mkdir(parents=True)
    (bundle / "veri" / "semboller.csv").write_text("x", encoding="utf-8")
    env: dict[str, str] = {}
    data = tmp_path / "veri-klasoru"
    masaustu.prepare_environment(data, bundle, env)
    assert data.is_dir() and Path.cwd() == data  # .cache/…, veri/izleme_listeleri.json buraya yazılır
    assert env["STRATLAB_DEPO_DIR"] == str(data / "depo")
    assert env["STRATLAB_CACHE_DIR"] == str(data / "fiyatlar")
    assert env["STRATLAB_SEMBOL_DOSYASI"] == str(bundle / "veri" / "semboller.csv")


def test_user_settings_are_not_overwritten_and_source_checkout_uses_repo_symbols(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    env = {"STRATLAB_DEPO_DIR": "D:/benim/depom"}
    masaustu.prepare_environment(tmp_path / "v", None, env)
    assert env["STRATLAB_DEPO_DIR"] == "D:/benim/depom"
    assert "STRATLAB_SEMBOL_DOSYASI" not in env  # paket değilse depodaki veri/semboller.csv


def test_port_choice_prefers_a_running_copy_then_the_first_free_port():
    ports = range(8000, 8004)
    assert masaustu.choose_port(ports, is_free=lambda p: p >= 8002, is_ours=lambda p: p == 8001) == (8001, True)
    assert masaustu.choose_port(ports, is_free=lambda p: p >= 8002, is_ours=lambda p: False) == (8002, False)
    with pytest.raises(RuntimeError, match="boş port"):
        masaustu.choose_port(ports, is_free=lambda p: False, is_ours=lambda p: False)


def test_self_test_starts_the_server_and_checks_page_and_api(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    for key in ("STRATLAB_DEPO_DIR", "STRATLAB_CACHE_DIR"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)
    assert masaustu.main(["--test"]) == 0
    assert (tmp_path / "StratejiLab").is_dir()
    os.chdir(tmp_path)  # başka testler etkilenmesin


def test_app_window_uses_chrome_then_edge_on_windows():
    env = {"ProgramFiles": r"C:\PF", "ProgramFiles(x86)": r"C:\PF86", "LOCALAPPDATA": r"C:\LA"}
    edge = r"C:\PF86\Microsoft\Edge\Application\msedge.exe"
    chrome = r"C:\LA\Google\Chrome\Application\chrome.exe"
    url = "http://127.0.0.1:8000/"
    both = masaustu.app_window_command(url, "win32", env, exists=lambda p: p in (edge, chrome))
    assert both == [chrome, f"--app={url}"]
    assert masaustu.app_window_command(url, "win32", env, exists=lambda p: p == edge) == [edge, f"--app={url}"]
    assert masaustu.app_window_command(url, "win32", env, exists=lambda p: False) is None
    assert masaustu.app_window_command(url, "linux", env, exists=lambda p: True) is None


def _build_script():
    import importlib.util

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("exe_olustur", root / "araclar" / "exe_olustur.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_build_script_bundles_page_files_and_symbols_and_leaves_out_streamlit():
    args = _build_script().pyinstaller_args()
    data = [args[i + 1] for i, a in enumerate(args) if a == "--add-data"]
    sources = [Path(d.rsplit(os.pathsep, 1)[0]) for d in data]
    assert all(source.exists() for source in sources), sources
    assert {source.name for source in sources} == {"static", "semboller.csv"}
    assert (sources[0] / "index.html").exists() or (sources[1] / "index.html").exists()
    excluded = {args[i + 1] for i, a in enumerate(args) if a == "--exclude-module"}
    assert {"streamlit", "plotly"} <= excluded
    assert args[0].endswith("masaustu.py") and "--onefile" in args


def test_self_test_can_also_check_real_candles_for_one_symbol(monkeypatch):
    # --canli SEMBOL: Windows derlemesi gerçek Yahoo verisini de dener. Burada ağ yok: sahte sunucu cevabı.
    answers = {
        "http://x/": b'<div id="grafik"></div>',
        "http://x/static/js/app.js": b"", "http://x/static/css/app.css": b"",
        "http://x/api/symbols": b"[" + b",".join([b"{}"] * 150) + b"]",
        "http://x/api/candles?symbol=AAPL": b'{"candles": [' + b",".join([b"{}"] * 300) + b"]}",
        "http://x/api/candles?symbol=BOS": b'{"candles": []}',
    }

    class Answer:
        def __init__(self, body):
            self.body = body

        def read(self):
            return self.body

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(masaustu._LOCAL, "open", lambda url, timeout=None: Answer(answers[url]))
    assert masaustu.self_test("http://x/") is True
    assert masaustu.self_test("http://x/", live_symbol="AAPL") is True
    assert masaustu.self_test("http://x/", live_symbol="BOS") is False


def test_web_app_starts_without_the_modules_left_out_of_the_program():
    """Programa alınmayan modüller (exe_olustur --exclude-module) yokken web uygulaması yüklenebilmeli.

    01.12: G-083 web uygulamasına stratlab.ui.watchlists'i ekledi; stratlab.ui programdan çıkarıldığı için
    StratejiLab.exe açılmadı. Bu test aynı durumu Windows'a gerek kalmadan yakalar.
    """
    import subprocess
    import sys
    import textwrap

    args = _build_script().pyinstaller_args()
    excluded = sorted(args[i + 1] for i, a in enumerate(args) if a == "--exclude-module")
    code = textwrap.dedent(
        """
        import importlib.abc
        import sys

        EXCLUDED = %r

        class LeftOut(importlib.abc.MetaPathFinder):
            def find_spec(self, name, path=None, target=None):
                if any(name == m or name.startswith(m + ".") for m in EXCLUDED):
                    raise ModuleNotFoundError(f"No module named {name!r} (programa alınmıyor)")
                return None

        sys.meta_path.insert(0, LeftOut())
        import stratlab.web.app
        import stratlab.web.masaustu
        """
    ) % (excluded,)
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=180)
    assert result.returncode == 0, result.stderr[-3000:]


def test_run_calls_freeze_support(monkeypatch):
    """Windows'ta alt süreç başlatabilmek için freeze_support çağrılmalı."""
    import multiprocessing

    called = []
    monkeypatch.setattr(multiprocessing, "freeze_support", lambda: called.append(True))
    monkeypatch.setattr(masaustu, "main", lambda argv=None: 0)
    assert masaustu.run() == 0
    assert called == [True]
