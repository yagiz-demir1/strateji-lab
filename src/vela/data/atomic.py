"""Atomik metin kaydı: önce geçici dosyaya yazılır, sonra asıl dosyanın yerine konur (yarım dosya kalmaz).

Program kapanırken ya da disk dolunca yarım yazılmış bir liste, alarm ya da günlük dosyası kalmasın diye
kullanıcının verisini yazan her yer bunu kullanır (08.12: aynı on satır dokuz modülde ayrı ayrı duruyordu).
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def atomic_write_text(path: str | os.PathLike, text: str, *, newline: str | None = None) -> None:
    """`text`'i `path`'e UTF-8 olarak yazar; klasör yoksa oluşturur.

    Geçici dosya aynı klasörde açılır (ad değiştirme aynı diskte atomiktir). Hata olursa geçici dosya silinir ve
    eski dosya olduğu gibi kalır. newline: `open`'daki gibi (None: işletim sisteminin satır sonu; "": olduğu gibi).
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline=newline) as handle:
            handle.write(text)
        os.replace(temp, path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


def atomic_write_with(path: str | os.PathLike, write) -> None:
    """`write(geçici_yol)` dosyayı yazar (ör. Parquet), sonra asıl dosyanın yerine konur; hata olursa eski dosya kalır.

    Metin olmayan dosyalar için (08.12: gece veri hazırlamanın fiyat dosyası, `data/nightly.py`).
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    os.close(fd)
    try:
        write(Path(temp))
        os.replace(temp, path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise
