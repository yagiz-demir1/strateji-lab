"""08.12 temizlik: "geçici dosyaya yaz, sonra yerine koy" tek yerde (`vela.data.atomic`).

Aynı on satır dokuz modülde ayrı ayrı yazılmıştı (izleme listeleri, alarmlar, çizimler, kayıtlı strateji ve
göstergeler, ileri test günlüğü, kağıt işlem, takvim, makro). Davranış aynı kalmalı: yarım dosya kalmaz, hata
olursa eski dosya durur ve geçici dosya silinir, satır sonu çağıranın istediği gibidir.
"""

import os
import re
from pathlib import Path

import pytest

from vela.data.atomic import atomic_write_text

SRC = Path(__file__).resolve().parents[1] / "src" / "vela"


def test_writes_text_and_creates_missing_folders(tmp_path):
    path = tmp_path / "alt" / "klasor" / "dosya.json"
    atomic_write_text(path, "şğü: 1\n")
    assert path.read_text(encoding="utf-8") == "şğü: 1\n"
    assert [p.name for p in path.parent.iterdir()] == ["dosya.json"]  # geçici dosya kalmaz


def test_replaces_an_existing_file(tmp_path):
    path = tmp_path / "dosya.txt"
    path.write_text("eski", encoding="utf-8")
    atomic_write_text(path, "yeni")
    assert path.read_text(encoding="utf-8") == "yeni"


def test_failure_keeps_the_old_file_and_leaves_no_temp_file(tmp_path, monkeypatch):
    path = tmp_path / "klasor" / "dosya.txt"
    path.parent.mkdir()
    path.write_text("eski", encoding="utf-8")

    def broken(source, target):
        raise OSError("disk dolu")

    monkeypatch.setattr(os, "replace", broken)
    with pytest.raises(OSError, match="disk dolu"):
        atomic_write_text(path, "yeni")
    assert path.read_text(encoding="utf-8") == "eski"
    assert [p.name for p in path.parent.iterdir()] == ["dosya.txt"]


@pytest.mark.parametrize("newline, expected", [("", b"a\nb\r\nc"), ("\n", b"a\nb\r\nc")])
def test_newline_is_written_as_asked(tmp_path, newline, expected):
    path = tmp_path / "dosya.csv"
    atomic_write_text(path, "a\nb\r\nc", newline=newline)
    assert path.read_bytes() == expected


def test_default_newline_is_the_platform_one_like_before(tmp_path):
    """JSON dosyaları (listeler, alarmlar, çizimler) eskiden `newline` verilmeden yazılıyordu: değişmesin."""
    path = tmp_path / "dosya.json"
    atomic_write_text(path, "a\nb")
    assert path.read_bytes() == b"a" + os.linesep.encode() + b"b"


def test_no_other_module_repeats_the_temp_file_dance():
    """Parquet deposu (`data/store.py`) metin yazmadığı için kendi yolunu kullanır; başka kopya olmamalı."""
    users = sorted(path.relative_to(SRC).as_posix() for path in SRC.rglob("*.py")
                   if re.search(r"\bmkstemp\(", path.read_text(encoding="utf-8")))
    assert users == ["data/atomic.py", "data/store.py"]
