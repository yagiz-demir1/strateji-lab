"""Deney tanımı, deney motoru ve komut satırı arayüzü (G-049).

Bir deney JSON bir tanımdır (YOL_HARITASI.md ilke 3): varlık, strateji ağacı, tarih, maliyet, dönem.
Aynı tanım her zaman aynı özeti verir; her çalıştırma kod sürümü ve veri özetiyle kaydedilir (ilke 6).
"""

from stratlab.experiments.spec import spec_hash, validate_spec
from stratlab.experiments.runner import run_experiment

__all__ = ["validate_spec", "spec_hash", "run_experiment"]
