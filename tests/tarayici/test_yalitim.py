"""08.12 temizlik: tarayıcı testlerinin sunucusu testler arasında depoya dosya yazmaz.

Sunucu bütün testler boyunca açık kalır. Test başına ayarlar her testin sonunda geri alınınca, o anda süren ya da
sonradan gelen bir istek (ör. liste fiyatları) varsayılan yollara yazıyordu: bir tam çalıştırmadan sonra depoda
`.cache/prices` altında 25 sembolün sahte fiyatı kalıyordu.
"""

import os
from pathlib import Path

from helpers import temporary_paths

REPO = Path(__file__).resolve().parents[2]


def test_between_tests_every_path_points_to_the_session_folder(server, monkeypatch):
    monkeypatch.undo()  # testler arasındaki durum: test başına ayarlar geri alınmış
    for name in temporary_paths(Path("x")):
        value = os.environ.get(name)
        assert value, name
        assert server.between_tests in Path(value).parents, name
        assert REPO not in Path(value).parents, name


def test_request_between_tests_fills_the_session_cache_not_the_repository(server, monkeypatch):
    import urllib.request

    monkeypatch.undo()
    before = set((REPO / ".cache" / "prices").glob("*")) if (REPO / ".cache" / "prices").is_dir() else set()
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
            server.url + "api/quotes?symbols=PL%3DF", timeout=30) as response:
        assert response.status == 200
    after = set((REPO / ".cache" / "prices").glob("*")) if (REPO / ".cache" / "prices").is_dir() else set()
    assert after == before
