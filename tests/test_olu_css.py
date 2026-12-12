"""Ölü stil bekçisi (G-440): `app.css`'teki her sınıf sayfada bir yerde kullanılıyor olmalı.

Bir özellik değişince eski stilleri kalır (12.12 taramasında walk-forward'ın eski pencere listesi bulundu). Sınıf
"kullanılıyor" sayılır: adı `index.html`'de, `static/js` altında ya da sunucu kodunda (`src/**/*.py`) tam kelime olarak
geçiyorsa; ya da JS onu şablonla kuruyorsa (ör. `sonuc-${row.verdict}` → `sonuc-gecti`).
"""

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
STATIC = SRC / "vela" / "web" / "static"


def _css_classes() -> set[str]:
    css = re.sub(r"/\*.*?\*/", "", (STATIC / "css" / "app.css").read_text(encoding="utf-8"), flags=re.S)
    selectors = re.sub(r"\{[^{}]*\}", "{}", css)  # bildirimler atılır: 0.5 gibi sayılar ve url(...) sınıf sanılmasın
    return set(re.findall(r"\.([A-Za-z_][\w-]*)", selectors))


def test_every_css_class_is_used_by_the_page():
    paths = [STATIC / "index.html", *sorted((STATIC / "js").glob("*.js")), *sorted(SRC.rglob("*.py"))]
    text = "\n".join(path.read_text(encoding="utf-8") for path in paths)
    words = set(re.findall(r"[A-Za-z_][\w-]*", text))
    built = set(re.findall(r"([A-Za-z_][\w-]*-)\$\{", text))  # `sonuc-${...}` gibi şablonların sabit başı
    unused = sorted(name for name in _css_classes()
                    if name not in words and not any(name.startswith(prefix) for prefix in built))
    assert not unused, "app.css'te sayfanın kullanmadığı sınıflar (sil ya da kullan): " + ", ".join(unused)
