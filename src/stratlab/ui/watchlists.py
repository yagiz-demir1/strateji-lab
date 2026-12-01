"""İzleme listeleri ve çoklu grafik yerleşimi (G-067).

Kullanıcının listeleri `veri/izleme_listeleri.json` dosyasında `{ad: [sembol, ...]}` olarak tutulur
(`STRATLAB_IZLEME_DOSYASI` ile değişir). Hazır listeler (BIST30, DAX40, NASDAQ100, Emtia) dosyada olmasa da görünür,
değiştirilemez ve silinemez. Listeleri yeni web arayüzünün sağ paneli kullanır.
"""

import json
import os
import tempfile
from pathlib import Path

from stratlab.data.symbols import load_symbols, select_symbols

DEFAULT_PATH = Path("veri") / "izleme_listeleri.json"
BUILTIN = ("BIST30", "DAX40", "NASDAQ100", "Emtia")


def _path() -> Path:
    return Path(os.environ.get("STRATLAB_IZLEME_DOSYASI") or DEFAULT_PATH)


def _builtin_lists() -> dict[str, list[str]]:
    return {
        "BIST30": select_symbols(index="BIST30"),
        "DAX40": select_symbols(index="DAX40"),
        "NASDAQ100": select_symbols(index="NASDAQ100"),
        "Emtia": select_symbols(group="emtia"),
    }


def _read_user_lists() -> dict[str, list[str]]:
    """Kullanıcı listeleri; dosya yoksa ya da okunamıyorsa boş sözlük."""
    path = _path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_user_lists(lists: dict[str, list[str]]) -> None:
    """Atomik kayıt: geçici dosyaya yazılır, sonra adı değiştirilir (yarım dosya kalmaz)."""
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(lists, handle, ensure_ascii=False, indent=2)
        os.replace(temp, path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


def load_watchlists() -> dict[str, list[str]]:
    """Hazır listeler (önce) ve kullanıcının listeleri."""
    return {**_builtin_lists(), **_read_user_lists()}


def save_watchlist(name: str, symbols: list[str]) -> None:
    """Listeyi kaydeder ya da günceller. Boş ad, hazır liste adı ya da listede (G-062) olmayan sembol → ValueError."""
    if not name or not name.strip():
        raise ValueError("İzleme listesinin adı boş olamaz.")
    if name in BUILTIN:
        raise ValueError(f"{name} hazır bir liste; değiştirilemez.")
    known = set(load_symbols()["symbol"])
    unknown = [symbol for symbol in symbols if symbol not in known]
    if unknown:
        raise ValueError(f"Sembol listesinde olmayan semboller: {', '.join(unknown)}")
    lists = _read_user_lists()
    lists[name] = list(symbols)
    _write_user_lists(lists)


def delete_watchlist(name: str) -> None:
    """Kullanıcının listesini siler; hazır listeler silinemez (ValueError). Olmayan liste sessizce geçilir."""
    if name in BUILTIN:
        raise ValueError(f"{name} hazır bir liste; silinemez.")
    lists = _read_user_lists()
    if name in lists:
        del lists[name]
        _write_user_lists(lists)


def grid_layout(n: int, columns: int = 3) -> list[list[int]]:
    """n grafiğin satır/sütun yerleşimi: grid_layout(7, 3) → [[0, 1, 2], [3, 4, 5], [6]]."""
    return [list(range(start, min(start + columns, n))) for start in range(0, n, columns)]
