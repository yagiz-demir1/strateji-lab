"""Kurulu sürüm (06.12): ekranın altında "Vela · sürüm …" olarak görünür (`GET /api/surum`).

ZIP kurulumunda `araclar/guncelle.py` sürümü `.cache/surum.json`'a yazar; Git kurulumunda son commit okunur.
Kurulum klasörü `VELA_KURULUM_DIR` ile değişir (testler). Paketlenmiş programda (Vela.exe) sürüm programın
içindeki `surum.json`'dadır (`araclar/exe_olustur.py` yazar).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def bundle_root() -> Path | None:
    base = getattr(sys, "_MEIPASS", None)
    return Path(base) if getattr(sys, "frozen", False) and base else None


def install_root() -> Path:
    return Path(os.environ.get("VELA_KURULUM_DIR") or Path(__file__).resolve().parents[3])


def installed_version(root: Path | None = None) -> dict:
    """{"sha": kısa sha|None, "date": "YYYY-AA-GG"|None, "source": "zip"|"git"|None}."""
    bundle = bundle_root()
    if bundle is not None:
        try:
            data = json.loads((bundle / "surum.json").read_text(encoding="utf-8"))
            return {"sha": str(data["sha"])[:7], "date": data.get("date") or None, "source": "exe"}
        except (OSError, ValueError, KeyError):
            return {"sha": None, "date": None, "source": "exe"}
    root = root or install_root()
    try:
        data = json.loads((root / ".cache" / "surum.json").read_text(encoding="utf-8"))
        return {"sha": str(data["sha"])[:7], "date": data.get("date") or None, "source": data.get("source", "zip")}
    except (OSError, ValueError, KeyError):
        pass
    if (root / ".git").exists():
        try:
            out = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%H %cs"], capture_output=True,
                                 text=True, timeout=5, check=True).stdout.split()
            return {"sha": out[0][:7], "date": out[1], "source": "git"}
        except (OSError, subprocess.SubprocessError, IndexError):
            pass
    return {"sha": None, "date": None, "source": None}
