"""G-276: arayüz ayarları (`vela.*` localStorage anahtarları) bilgisayardaki dosyada da saklanır.

Vela.exe'nin penceresi gizli moddaydı: tema, dil, saat, göstergeler… her kapanışta siliniyordu (Yağız 11.12).
Sayfa bütün `vela.*` anahtarlarını `veri/arayuz_ayarlari.json`'a eşitler (`js/kalici.js`); açılışta eksikleri
oradan doldurur.
"""

import json

import pytest
from fastapi.testclient import TestClient

from vela.web.app import create_app
from vela.web.masaustu import window_start_options

BASE = "http://127.0.0.1:8000"
OWN = {"Origin": BASE}
URL = "/api/arayuz-ayarlari"


@pytest.fixture
def path(tmp_path, monkeypatch):
    file = tmp_path / "arayuz_ayarlari.json"
    monkeypatch.setenv("VELA_ARAYUZ_AYAR_DOSYASI", str(file))
    return file


@pytest.fixture
def client(tmp_path, path):
    return TestClient(create_app(store_root=tmp_path / "depo", results_db=tmp_path / "s.sqlite"), base_url=BASE)


def test_settings_are_empty_until_saved_and_kept_in_a_file(client, path, tmp_path):
    assert client.get(URL).json() == {"ayarlar": {}}
    values = {"vela.tema": "acik", "vela.dil": "en", "vela.saat": '{"zone":"Asia/Tokyo"}'}
    assert client.put(URL, json={"ayarlar": values}, headers=OWN).json() == {"ayarlar": values}
    assert json.loads(path.read_text(encoding="utf-8")) == values
    again = TestClient(create_app(store_root=tmp_path / "d2", results_db=tmp_path / "s2.sqlite"), base_url=BASE)
    assert again.get(URL).json() == {"ayarlar": values}
    # Tam liste yazılır: listede olmayan anahtar silinir.
    client.put(URL, json={"ayarlar": {"vela.tema": "koyu"}}, headers=OWN)
    assert client.get(URL).json() == {"ayarlar": {"vela.tema": "koyu"}}


def test_post_works_like_put_for_page_close(client, path):
    # Sayfa kapanırken navigator.sendBeacon sadece POST gönderir.
    client.post(URL, content=json.dumps({"ayarlar": {"vela.tema": "acik"}}), headers=OWN)
    assert client.get(URL).json() == {"ayarlar": {"vela.tema": "acik"}}


def test_only_vela_text_settings_are_kept(client, path):
    response = client.put(URL, json={"ayarlar": {"vela.tema": "acik", "baska": "x", "vela.sayi": 5}}, headers=OWN)
    assert response.json() == {"ayarlar": {"vela.tema": "acik"}}


def test_too_large_settings_are_refused(client, path):
    response = client.put(URL, json={"ayarlar": {"vela.strateji.kod": "x" * 3_000_000}}, headers=OWN)
    assert response.status_code == 413
    assert client.get(URL).json() == {"ayarlar": {}}


def test_writing_only_from_own_page(client, path):
    response = client.put(URL, json={"ayarlar": {"vela.tema": "acik"}}, headers={"Origin": "https://baska.example"})
    assert response.status_code == 403
    assert not path.exists()


def test_broken_file_counts_as_empty(client, path):
    path.write_text("{bozuk", encoding="utf-8")
    assert client.get(URL).json() == {"ayarlar": {}}


def test_window_keeps_web_storage_between_runs(tmp_path):
    # Kökten çözüm: pywebview varsayılan olarak gizli modda (private_mode=True) her kapanışta saklamayı siler.
    options = window_start_options(tmp_path)
    assert options["private_mode"] is False
    assert options["storage_path"] == str(tmp_path / "pencere")
