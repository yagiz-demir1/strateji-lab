"""Eklenti paketlerini yükleme (göstergeler ve stratejiler için ortak)."""

import importlib
import pkgutil


def import_submodules(package: str) -> list[str]:
    """Paketteki her modülü içe aktarır (modüller içe aktarılınca kendini kaydeder); yüklenen modül adlarını döndürür.

    Yanlış paket adı sessizce yutulmaz (ModuleNotFoundError). Aynı modül ikinci kez içe aktarılmaz (Python
    önbelleği), bu yüzden tekrar çağrılabilir.
    """
    pkg = importlib.import_module(package)
    loaded = []
    for info in pkgutil.iter_modules(pkg.__path__):
        importlib.import_module(f"{package}.{info.name}")
        loaded.append(info.name)
    return loaded
