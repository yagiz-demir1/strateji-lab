"""Kayıtlı Python stratejileri (G-103): strateji panelinde yazılan kod dosya olarak saklanır.

Dosyalar `veri/stratejiler/<dosya>.py` (`STRATLAB_STRATEJI_DIR` ile değişir; G-070 formül kartları da bu klasörde,
`.json` olarak). Kod kaydedilirken çalıştırılmaz: geçerliliği `check_code` (G-093) ile, adı `@strateji(...)`
dekoratöründen AST ile okunur. Dosya adı stratejinin adından üretilir ("Ortalama üstü" → `ortalama-ustu`).
"""

import ast
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from stratlab.strategies.sandbox import check_code

DEFAULT_DIR = Path("veri") / "stratejiler"
MAX_CODE = 50_000
_FILE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
_TURKISH = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
                          "Ç": "c", "Ğ": "g", "İ": "i", "I": "i", "Ö": "o", "Ş": "s", "Ü": "u",
                          "â": "a", "î": "i", "û": "u"})


def _folder() -> Path:
    return Path(os.environ.get("STRATLAB_STRATEJI_DIR") or DEFAULT_DIR)


def slugify(name: str) -> str:
    """Stratejinin adından dosya adı: küçük harf, Türkçe harfler sadeleşir, harf ve rakam dışı tire olur."""
    text = name.translate(_TURKISH).lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:64].strip("-")


def strategy_name(code: str) -> str:
    """`@strateji(ad="...")` ya da `@strateji("...")` dekoratöründeki ad (kod çalıştırılmaz). Yoksa ValueError."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise ValueError(f"Sözdizimi hatası: satır {exc.lineno}") from None
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if not (isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Name)
                    and decorator.func.id == "strateji"):
                continue
            values = [kw.value for kw in decorator.keywords if kw.arg == "ad"] + decorator.args[:1]
            for value in values:
                if isinstance(value, ast.Constant) and isinstance(value.value, str) and value.value.strip():
                    return value.value.strip()
            raise ValueError('@strateji dekoratöründe ad metin olarak yazılmalı: @strateji(ad="Stratejinin adı")')
    raise ValueError('Kodda @strateji(ad="...") ile işaretli bir fonksiyon yok.')


def _path(file: str) -> Path:
    """Dosya adını doğrular (klasör dışına çıkılamaz); geçersiz ya da olmayan dosya → KeyError."""
    if not isinstance(file, str) or not _FILE.match(file):
        raise KeyError(f"Geçersiz strateji dosyası: {file!r}")
    path = _folder() / f"{file}.py"
    if not path.is_file():
        raise KeyError(f"Kayıtlı strateji yok: {file}")
    return path


def save_strategy(code: str, overwrite: bool = False) -> dict:
    """Kodu adından türetilen dosyaya yazar; {"file", "name"} döndürür.

    Hatalı kod (sözdizimi, izin verilmeyen içe aktarma ya da ad, adsız strateji, çok uzun) → ValueError.
    Aynı dosya varsa ve overwrite yoksa → FileExistsError.
    """
    if not isinstance(code, str) or len(code) > MAX_CODE:
        raise ValueError(f"Kod en fazla {MAX_CODE} karakter olabilir.")
    check_code(code)
    name = strategy_name(code)
    file = slugify(name)
    if not _FILE.match(file):
        raise ValueError(f"Stratejinin adından dosya adı üretilemedi: {name!r} (harf ya da rakam içermeli)")
    folder = _folder()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{file}.py"
    if path.exists() and not overwrite:
        raise FileExistsError(f"Bu adla kayıtlı bir strateji var: {name}")
    fd, temp = tempfile.mkstemp(dir=folder, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(code)
        os.replace(temp, path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise
    return {"file": file, "name": name}


def list_strategies() -> list[dict]:
    """Kayıtlı stratejiler (en yeni önce): {"file", "name", "updated_at"}. Adı okunamayan dosya adıyla listelenir."""
    folder = _folder()
    if not folder.is_dir():
        return []
    items = []
    for path in folder.glob("*.py"):
        if not _FILE.match(path.stem):
            continue
        try:
            name = strategy_name(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            name = path.stem
        modified = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
        items.append({"file": path.stem, "name": name, "updated_at": modified.isoformat()})
    return sorted(items, key=lambda item: item["updated_at"], reverse=True)


def load_strategy(file: str) -> dict:
    """{"file", "name", "code"}; geçersiz ya da olmayan dosya → KeyError."""
    code = _path(file).read_text(encoding="utf-8")
    try:
        name = strategy_name(code)
    except ValueError:
        name = file
    return {"file": file, "name": name, "code": code}


def delete_strategy(file: str) -> None:
    """Dosyayı siler; geçersiz ya da olmayan dosya → KeyError."""
    _path(file).unlink()
