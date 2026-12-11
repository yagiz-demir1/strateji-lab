"""G-275: ilk açılış rehberinin "görüldü" bilgisi bilgisayarda (veri klasöründe) saklanır.

Vela.exe'nin penceresi (pywebview) gizli modda açılır: tarayıcı saklaması (localStorage) her kapanışta silinir.
Bu yüzden rehber her açılışta yeniden çıkıyordu (Yağız 11.12). Bilgi artık `veri/rehber.json`'dadır.
"""

import json

import pytest
from fastapi.testclient import TestClient

from vela.web.app import create_app

BASE = "http://127.0.0.1:8000"
OWN = {"Origin": BASE}


@pytest.fixture
def client(tmp_path):
    app = create_app(store_root=tmp_path / "depo", results_db=tmp_path / "sonuc.sqlite")
    return TestClient(app, base_url=BASE)


def test_guide_is_unseen_until_marked_and_the_mark_is_kept_in_a_file(client, tmp_path, monkeypatch):
    path = tmp_path / "rehber.json"
    monkeypatch.setenv("VELA_REHBER_DOSYASI", str(path))
    assert client.get("/api/rehber").json() == {"goruldu": False}
    assert client.post("/api/rehber/goruldu", headers=OWN).json() == {"goruldu": True}
    assert client.get("/api/rehber").json() == {"goruldu": True}
    assert json.loads(path.read_text(encoding="utf-8"))["goruldu"] is True
    # Yeni bir sunucu (programı kapatıp açmak) aynı dosyayı okur.
    again = TestClient(create_app(store_root=tmp_path / "depo2", results_db=tmp_path / "s2.sqlite"), base_url=BASE)
    assert again.get("/api/rehber").json() == {"goruldu": True}


def test_marking_only_from_own_page(client, tmp_path, monkeypatch):
    monkeypatch.setenv("VELA_REHBER_DOSYASI", str(tmp_path / "rehber.json"))
    response = client.post("/api/rehber/goruldu", headers={"Origin": "https://baska-site.example"})
    assert response.status_code == 403
    assert client.get("/api/rehber").json() == {"goruldu": False}


def test_broken_file_counts_as_unseen(client, tmp_path, monkeypatch):
    path = tmp_path / "rehber.json"
    path.write_text("{bozuk", encoding="utf-8")
    monkeypatch.setenv("VELA_REHBER_DOSYASI", str(path))
    assert client.get("/api/rehber").json() == {"goruldu": False}
