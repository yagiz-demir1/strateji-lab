"""G-075: Web ön yüzü iskeleti.

Sayfanın gerekli öğeleri ve bağlanan dosyaları burada; JavaScript fonksiyonları `tests/js/*.test.mjs`'de
(`node --test`). Node kurulu değilse JavaScript testleri atlanır.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stratlab.web.app import STATIC_DIR, create_app

REPO_ROOT = Path(__file__).resolve().parents[1]
JS_TESTS = sorted((REPO_ROOT / "tests" / "js").glob("*.test.mjs"))
REQUIRED_IDS = ["sembol-ara", "zaman-dilimleri", "log-olcek", "cizim-araclari", "mum-bilgisi", "grafik", "durum",
                "alt-panel", "liste-secimi", "sembol-listesi"]


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(store_root=tmp_path / "depo"))


def test_index_has_required_elements(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    html = response.text
    for element_id in REQUIRED_IDS:
        assert f'id="{element_id}"' in html, element_id
    assert '<html lang="tr">' in html


def test_linked_files_are_served_with_right_type(client):
    html = client.get("/").text
    links = re.findall(r'(?:src|href)="(/static/[^"]+)"', html)
    assert any(link.endswith(".js") for link in links) and any(link.endswith(".css") for link in links)
    for link in links:
        response = client.get(link)
        assert response.status_code == 200, link
        if link.endswith(".js"):
            assert response.headers["content-type"].startswith("text/javascript"), link
        if link.endswith(".css"):
            assert response.headers["content-type"].startswith("text/css"), link


def test_javascript_imports_point_to_existing_files(client):
    # Tarayıcı modülleri göreli yolla yükler; olmayan bir dosya sayfayı tamamen boş bırakır.
    for js_file in (STATIC_DIR / "js").glob("*.js"):
        for target in re.findall(r"""from\s+['"](\.{1,2}/[^'"]+)['"]""", js_file.read_text(encoding="utf-8")):
            path = (js_file.parent / target).resolve()
            assert path.is_file(), f"{js_file.name}: {target}"
            served = "/static/" + path.relative_to(STATIC_DIR).as_posix()
            assert client.get(served).status_code == 200, served


def test_chart_library_license_and_attribution(client):
    vendor = STATIC_DIR / "vendor"
    assert (vendor / "lightweight-charts.standalone.production.mjs").is_file()
    assert "Apache License" in (vendor / "LIGHTWEIGHT-CHARTS-LICENSE.txt").read_text(encoding="utf-8")
    # Lisans, TradingView'e atıf ve bağlantı istiyor.
    html = client.get("/").text
    assert "https://www.tradingview.com/" in html and "TradingView" in html


@pytest.mark.skipif(shutil.which("node") is None, reason="Node kurulu değil; JavaScript testleri atlandı")
def test_javascript_unit_tests_pass():
    assert JS_TESTS, "tests/js altında test yok"
    result = subprocess.run(["node", "--test", *map(str, JS_TESTS)], cwd=REPO_ROOT, capture_output=True,
                            text=True, timeout=120, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
