"""12.12: GitHub'da testler birkaç makineye bölünür (`VELA_TEST_PARCASI="1/3"`).

Bölme her testi tam bir parçaya koymalı: hiçbir test iki kez çalışmamalı ya da hiç çalışmadan kalmamalı.
"""

import pytest

from helpers import parse_test_part, part_of_tests


def test_every_test_is_in_exactly_one_part():
    names = [f"tests/test_{i // 7}.py::test_{i}" for i in range(50)]
    parts = [part_of_tests(names, part, 3) for part in (1, 2, 3)]
    assert sorted(sum(parts, [])) == sorted(names)
    assert all(abs(len(part) - len(names) / 3) < 1 for part in parts)  # parçalar eşit büyüklükte
    assert parts[0] == [name for name in names if name in parts[0]]  # sıra korunur


def test_tests_of_one_file_are_spread_over_parts():
    """Bir dosyanın testleri (çoğu zaman benzer süreli) tek makinede toplanmaz."""
    names = [f"tests/tarayici/test_a.py::test_{i}" for i in range(6)] + ["tests/test_b.py::test_x"]
    assert all(any(name.startswith("tests/tarayici/test_a.py") for name in part_of_tests(names, part, 3))
               for part in (1, 2, 3))


@pytest.mark.parametrize("text, expected", [("", None), ("1/1", (1, 1)), ("2/3", (2, 3)), (" 3/3 ", (3, 3))])
def test_part_setting_is_read(text, expected):
    assert parse_test_part(text) == expected


@pytest.mark.parametrize("text", ["0/3", "4/3", "1", "a/b", "1/0"])
def test_bad_part_setting_is_refused(text):
    with pytest.raises(ValueError, match="VELA_TEST_PARCASI"):
        parse_test_part(text)
