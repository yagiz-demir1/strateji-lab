"""İzleme listeleri ynetimi ve grafik yerleŘimi modl (G-067).

Kullanıcının oluŘturduđu listeleri JSON dosyasında saklar ve yerleŘik (BIST30 vb.)
listeleri sunar. oklu grafik grnm iin ızgara dzenini hesaplar.
"""

import json
import os
import tempfile
from pathlib import Path

from stratlab.data.symbols import load_symbols, select_symbols

# İzleme listesi dosyası: STRATLAB_IZLEME_DOSYASI veya veri/izleme_listeleri.json
_DEFAULT_PATH = Path("veri") / "izleme_listeleri.json"


def _get_file_path() -> Path:
    """İzleme listesi dosyasının yolunu dndrr."""
    path_str = os.environ.get("STRATLAB_IZLEME_DOSYASI")
    if path_str:
        return Path(path_str)

    # Depo kkn bulmak iin stratlab/ui/watchlists.py'den 3 seviye yukarı ıkılır
    return Path(__file__).resolve().parents[3] / "veri" / "izleme_listeleri.json"


def load_watchlists() -> dict[str, list[str]]:
    """Kullanıcı listelerini dosyadan okur ve yerleŘik listelerle birleŘtirir.

    YerleŘik listeler en baŘta yer alır. Dosya yoksa sadece yerleŘik listeler dner.
    """
    # Ġnce yerleŘik listeleri hesapla
    result = {
        "BIST30": select_symbols(index="BIST30"),
        "DAX40": select_symbols(index="DAX40"),
        "NASDAQ100": select_symbols(index="NASDAQ100"),
        "Emtia": select_symbols(group="emtia"),
    }

    path = _get_file_path()
    if path.is_file():
        try:
            with open(path, "r", encoding="utf-8") as f:
                user_lists = json.load(f)
                if isinstance(user_lists, dict):
                    result.update(user_lists)
        except (json.JSONDecodeError, OSError):
            pass

    return result


def save_watchlist(name: str, symbols: list[str]) -> None:
    """Yeni bir İzleme listesi kaydeder veya var olanı gnceller.

    Hatalar:
    - Ad boŘsa veya sadece boŘluktan oluŘuyorsa ValueError.
    - Ad yerleŘik bir liste adıyla aynıysa ValueError.
    - Sembollerden biri geerli sembol listesinde yoksa ValueError.
    """
    if not name or not name.strip():
        raise ValueError("İzleme listesi adı boŘ olamaz.")

    builtin_names = {"BIST30", "DAX40", "NASDAQ100", "Emtia"}
    if name in builtin_names:
        raise ValueError(f"{name} yerleŘik bir listedir ve deđiŘtirilemez.")

    # Sembol dođrulaması
    all_symbols = set(load_symbols()["symbol"])
    for s in symbols:
        if s not in all_symbols:
            raise ValueError(f"Geersiz sembol: {s}")

    # Sadece kullanıcı listelerini oku
    path = _get_file_path()
    user_lists = {}
    if path.is_file():
        try:
            with open(path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    user_lists = loaded
        except (json.JSONDecodeError, OSError):
            pass

    user_lists[name] = symbols

    # Atomik yazma
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_path_str = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    temp_path = Path(temp_path_str)
    try:
        os.close(fd)
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(user_lists, f, ensure_ascii=False, indent=2)
        os.replace(temp_path, path)
    except Exception:
        if temp_path.exists():
            temp_path.unlink()
        raise


def delete_watchlist(name: str) -> None:
    """Kullanıcı izleme listesini siler. YerleŘik listeler silinemez."""
    builtin_names = {"BIST30", "DAX40", "NASDAQ100", "Emtia"}
    if name in builtin_names:
        raise ValueError(f"{name} yerleŘik bir listedir ve silinemez.")

    path = _get_file_path()
    if not path.is_file():
        return

    try:
        with open(path, "r", encoding="utf-8") as f:
            user_lists = json.load(f)
    except (json.JSONDecodeError, OSError):
        return

    if name in user_lists:
        del user_lists[name]

        # Atomik yazma
        fd, temp_path_str = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
        temp_path = Path(temp_path_str)
        try:
            os.close(fd)
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(user_lists, f, ensure_ascii=False, indent=2)
            os.replace(temp_path, path)
        except Exception:
            if temp_path.exists():
                temp_path.unlink()
            raise


def grid_layout(n: int, columns: int = 3) -> list[list[int]]:
    """n adet grafiđi belirtilen stun sayısına gre satırlara bler.

    Ġrnek: grid_layout(7, 3) -> [[0, 1, 2], [3, 4, 5], [6]]
    """
    res = []
    for i in range(0, n, columns):
        res.append(list(range(i, min(i + columns, n))))
    return res
