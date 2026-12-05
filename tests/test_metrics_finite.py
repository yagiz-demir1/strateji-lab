"""G-109: JSON'a yazılabilen sayı yardımcı fonksiyonu tek yerde durur."""

import ast
import math
from pathlib import Path

import numpy as np

from stratlab.metrics import finite_or_none

SRC = Path(__file__).resolve().parents[1] / "src"


def test_finite_or_none_values():
    assert finite_or_none(1) == 1.0 and isinstance(finite_or_none(1), float)
    assert finite_or_none(np.float64(0.25)) == 0.25
    assert finite_or_none("3.5") == 3.5
    for value in (float("nan"), math.inf, -math.inf, None, "metin", np.nan):
        assert finite_or_none(value) is None


def test_no_module_keeps_its_own_copy():
    """Aynı işi yapan ikinci bir fonksiyon (`_finite`, `finite_or_none`) başka modülde tanımlanmaz."""
    owners = []
    for path in SRC.rglob("*.py"):
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.FunctionDef) and node.name in ("_finite", "finite_or_none"):
                owners.append(path.relative_to(SRC).as_posix())
    assert owners == ["stratlab/metrics/__init__.py"]
