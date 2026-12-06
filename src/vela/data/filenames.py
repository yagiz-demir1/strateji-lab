"""Sembolden dosya adı: Windows'un ayırdığı adlardan kaçınır (06.12, gerçek veri denemesi).

Windows `CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9` adlarını aygıtlara ayırır; uzantı ya da ilk
noktadan sonrası fark etmez (`CON.DE.csv` de konsoldur). Böyle bir dosyayı açmak konsoldan okumaya başlar ve
sonsuza kadar bekler: Continental (CON.DE) Windows'ta hiç açılmıyordu. Bu adlar başına `_` eklenerek yazılır;
diğer bütün semboller eskisi gibi kalır (var olan önbellekler geçerli).
"""

from __future__ import annotations

RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def safe_stem(name: str) -> str:
    """Dosya adı kökü olarak güvenli hâli: ilk noktaya kadarki kısım ayrılmış bir adsa başına `_` eklenir."""
    first = name.split(".", 1)[0].rstrip(" ").upper()
    return f"_{name}" if first in RESERVED else name
