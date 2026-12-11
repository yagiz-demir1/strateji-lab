"""İlk açılış rehberinin "görüldü" bilgisi (G-275, Yağız 11.12).

Vela.exe'nin penceresi (pywebview) varsayılan olarak gizli modda açılır: tarayıcı saklaması (localStorage) her
kapanışta silinir, bu yüzden rehber her açılışta yeniden çıkıyordu. Bilgi bu bilgisayarda bir dosyada durur
(`veri/rehber.json`; masaüstü sürümünde veri klasörü `%LOCALAPPDATA%\\Vela`).

- `GET /api/rehber` → `{"goruldu": bool}`; dosya yoksa ya da bozuksa görülmemiş sayılır.
- `POST /api/rehber/goruldu`: işaretler (sadece kendi sayfamızdan, `check_own_page`).
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, Request

from vela.data.atomic import atomic_write_text

DEFAULT_PATH = Path("veri") / "rehber.json"


def guide_path() -> Path:
    return Path(os.environ.get("VELA_REHBER_DOSYASI") or DEFAULT_PATH)


def guide_seen() -> bool:
    try:
        data = json.loads(guide_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("goruldu") is True


def mark_guide_seen() -> None:
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    atomic_write_text(guide_path(), json.dumps({"goruldu": True, "zaman": stamp}, ensure_ascii=False))


def register_guide_routes(app: FastAPI, *, check_own_page: Callable[[Request], None]) -> None:
    @app.get("/api/rehber")
    def guide_state():
        return {"goruldu": guide_seen()}

    @app.post("/api/rehber/goruldu")
    def guide_mark(request: Request):
        check_own_page(request)
        mark_guide_seen()
        return {"goruldu": True}
