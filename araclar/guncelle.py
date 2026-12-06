"""Vela'yı açılışta günceller (Yağız, 06.12): ZIP ile indirilen kurulum da en son sürüme geçer.

`baslat.ps1` her açılışta çalıştırır (paketler kurulmadan önce; sadece Python'un kendi kütüphanesini kullanır):
1. Klasör Git ile indirildiyse hiçbir şey yapmaz (orada `git pull` çalışır).
2. GitHub'da ana dalın son sürümüne bakar (`api.github.com`, giriş gerekmez; depo herkese açık).
3. Kurulu sürümle aynıysa çıkar. Farklıysa o sürümün ZIP'ini indirir ve dosyaları klasöre yazar.
   - Kullanıcının verisi korunur: izleme listeleri, çizimler, anahtarlar, sonuçlar ve `.cache` (bunlar ZIP'te zaten yok;
     ZIP'te aynı adla bir dosya olsa bile üzerine yazılmaz).
   - Önceki sürümde olup yenisinde olmayan proje dosyaları silinir; projenin olmayan dosyaya dokunulmaz.
4. Sürüm `.cache/surum.json`'a yazılır; uygulama ekranın altında gösterir (`/api/surum`).
İnternet yoksa ya da bir şey ters giderse mevcut sürümle devam edilir.
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from typing import Callable

REPO = "yagiz-demir1/strateji-lab"
LATEST_URL = f"https://api.github.com/repos/{REPO}/commits/main"
ZIP_URL = "https://codeload.github.com/" + REPO + "/zip/{sha}"
STAMP = Path(".cache") / "surum.json"
TIMEOUT = 20
# Kullanıcının verisi: ZIP'te olsa bile üzerine yazılmaz, hiç silinmez.
PROTECTED = ("anahtarlar.env", "veri/izleme_listeleri.json", "veri/cizimler.json")
PROTECTED_DIRS = (".cache", ".git", ".venv", "results", "reports", "depo")


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "vela-guncelleme", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310 (sabit https adresleri)
        return response.read()


def fetch_json(url: str) -> dict:
    return json.loads(_fetch(url).decode("utf-8"))


def fetch_bytes(url: str) -> bytes:
    return _fetch(url)


def installed_version(root: Path) -> dict | None:
    """`.cache/surum.json`: sha, date (YYYY-AA-GG), source, files. Yoksa None."""
    path = Path(root) / STAMP
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _protected(name: str) -> bool:
    return name in PROTECTED or name.split("/", 1)[0] in PROTECTED_DIRS


def _read_archive(data: bytes) -> dict[str, bytes]:
    """ZIP → {göreli yol: içerik}. Üst klasör (strateji-lab-<sha>/) atılır; güvensiz yol varsa ValueError."""
    files = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            parts = PurePosixPath(info.filename).parts
            if len(parts) < 2 or PurePosixPath(info.filename).is_absolute() or ".." in parts or ":" in info.filename:
                raise ValueError(f"güvensiz dosya yolu: {info.filename}")
            files["/".join(parts[1:])] = archive.read(info)
    if not files:
        raise ValueError("ZIP boş")
    return files


def _write(root: Path, files: dict[str, bytes]) -> None:
    for name, content in files.items():
        if _protected(name):
            continue
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file() and target.read_bytes() == content:
            continue
        fd, temp = tempfile.mkstemp(dir=target.parent, suffix=".guncelleme")
        with open(fd, "wb") as handle:
            handle.write(content)
        Path(temp).replace(target)


def update(root: Path, get_json: Callable[[str], dict] = fetch_json,
           get_bytes: Callable[[str], bytes] = fetch_bytes) -> dict:
    """Döner: {"updated": bool, "sha": str|None, "source": "git"|"zip", "error": str|None}."""
    root = Path(root)
    if (root / ".git").exists():
        return {"updated": False, "sha": None, "source": "git", "error": None}
    current = installed_version(root) or {}
    try:
        latest = get_json(LATEST_URL)
        sha = str(latest["sha"])
        if sha == current.get("sha"):
            return {"updated": False, "sha": sha, "source": "zip", "error": None}
        files = _read_archive(get_bytes(ZIP_URL.format(sha=sha)))
        root.mkdir(parents=True, exist_ok=True)
        _write(root, files)
        for old in set(current.get("files") or []) - set(files):  # projeden çıkarılan dosyalar
            path = root / old
            if not _protected(old) and path.is_file():
                path.unlink()
        date = str(latest.get("commit", {}).get("committer", {}).get("date", ""))[:10]
        stamp = root / STAMP
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_text(json.dumps({"sha": sha, "date": date, "source": "zip", "files": sorted(files)},
                                    ensure_ascii=False), encoding="utf-8")
        return {"updated": True, "sha": sha, "source": "zip", "error": None}
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        return {"updated": False, "sha": current.get("sha"), "source": "zip", "error": str(exc)}


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    root = Path(__file__).resolve().parent.parent
    print("Güncelleme kontrol ediliyor...")
    result = update(root)
    if result["source"] == "git":
        print("Klasör Git ile indirilmiş; güncellemeyi git yapar.")
    elif result["error"]:
        print(f"Güncelleme kontrol edilemedi ({result['error']}); mevcut sürümle devam ediliyor.")
    elif result["updated"]:
        print(f"Yeni sürüm kuruldu: {result['sha'][:7]}")
    else:
        print(f"Vela güncel ({(result['sha'] or '')[:7]}).")
    return 0  # güncelleme olmasa da uygulama açılır


if __name__ == "__main__":
    sys.exit(main())
