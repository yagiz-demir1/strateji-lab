"""G-103: Kayıtlı Python stratejileri: dosyaya kaydetme, listeleme, açma, silme ve API'si."""

import os
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from stratlab.ui.saved_strategies import (MAX_CODE, delete_strategy, list_strategies, load_strategy, save_strategy,
                                          slugify, strategy_name)
from stratlab.web.app import create_app

BASE = "http://127.0.0.1:8000"
OWN = {"Origin": BASE}
CODE = '@strateji(ad="Ortalama üstü", parametreler={"n": 20})\ndef o(f, g, p):\n    return f.close > g.sma(p.n), f.close < g.sma(p.n)\n'
POSITIONAL = '@strateji("RSI dönüşü")\ndef r(f, g, p):\n    return g.rsi(14) < 30, g.rsi(14) > 60\n'


def folder():
    return Path(os.environ["STRATLAB_STRATEJI_DIR"])


def test_name_and_slug_are_read_without_running_the_code():
    assert strategy_name(CODE) == "Ortalama üstü" and strategy_name(POSITIONAL) == "RSI dönüşü"
    assert slugify("Ortalama üstü") == "ortalama-ustu" and slugify("  RSI ÇİFT dönüş! ") == "rsi-cift-donus"
    for bad in ("def o(f, g, p):\n    return 1, 1\n", "@strateji(ad=isim)\ndef o(f, g, p):\n    return 1, 1\n",
                "@strateji(ad='!!!')\ndef o(f, g, p):\n    return 1, 1\n"):
        with pytest.raises(ValueError):
            save_strategy(bad)


def test_save_list_load_delete():
    assert list_strategies() == []
    saved = save_strategy(CODE)
    assert saved == {"file": "ortalama-ustu", "name": "Ortalama üstü"}
    assert (folder() / "ortalama-ustu.py").read_text(encoding="utf-8") == CODE
    save_strategy(POSITIONAL)
    listed = list_strategies()
    assert {item["file"] for item in listed} == {"ortalama-ustu", "rsi-donusu"} and all(item["updated_at"] for item in listed)
    assert load_strategy("ortalama-ustu") == {"file": "ortalama-ustu", "name": "Ortalama üstü", "code": CODE}
    delete_strategy("ortalama-ustu")
    assert [item["file"] for item in list_strategies()] == ["rsi-donusu"]


def test_existing_name_needs_overwrite_and_bad_code_is_refused():
    save_strategy(CODE)
    with pytest.raises(FileExistsError):
        save_strategy(CODE + "# değişti\n")
    save_strategy(CODE + "# değişti\n", overwrite=True)
    assert load_strategy("ortalama-ustu")["code"].endswith("# değişti\n")
    for bad in ("import os\n" + CODE, CODE.replace("def o(f, g, p):", "def o(f, g, p:"), CODE + "x" * MAX_CODE):
        with pytest.raises(ValueError):
            save_strategy(bad, overwrite=True)


@pytest.mark.parametrize("file", ["../gizli", "yok", "a/b", "", "ORTALAMA"])
def test_bad_or_missing_files_are_key_errors(file):
    save_strategy(CODE)
    with pytest.raises(KeyError):
        load_strategy(file)
    with pytest.raises(KeyError):
        delete_strategy(file)


def test_formula_cards_in_the_same_folder_are_not_listed():
    folder().mkdir(parents=True, exist_ok=True)
    (folder() / "kart.json").write_text("{}", encoding="utf-8")
    save_strategy(CODE)
    assert [item["file"] for item in list_strategies()] == ["ortalama-ustu"]


@pytest.fixture
def client(tmp_path):
    def source(ticker, start, end):
        return pd.DataFrame({"open": [1.0], "high": [1.0], "low": [1.0], "close": [1.0], "volume": [1.0]},
                            index=pd.DatetimeIndex(["2024-01-02"], name="date"))
    return TestClient(create_app(source=source, store_root=tmp_path / "depo"), base_url=BASE)


def test_api_round_trip_and_errors(client):
    assert client.get("/api/strategies").json() == []
    response = client.post("/api/strategies", json={"code": CODE}, headers=OWN)
    assert response.status_code == 200 and response.json() == {"file": "ortalama-ustu", "name": "Ortalama üstü"}
    assert client.post("/api/strategies", json={"code": CODE}, headers=OWN).status_code == 409
    assert client.post("/api/strategies", json={"code": CODE, "overwrite": True}, headers=OWN).status_code == 200
    bad = client.post("/api/strategies", json={"code": "import os\n" + CODE}, headers=OWN)
    assert bad.status_code == 400 and "os" in bad.json()["detail"]
    assert client.get("/api/strategies/ortalama-ustu").json()["code"] == CODE
    assert client.get("/api/strategies/yok").status_code == 404
    assert client.delete("/api/strategies/ortalama-ustu", headers=OWN).status_code == 200
    assert client.get("/api/strategies").json() == []


def test_api_writes_only_from_our_own_page(client):
    other = {"Origin": "https://kotu.example"}
    assert client.post("/api/strategies", json={"code": CODE}, headers=other).status_code == 403
    save_strategy(CODE)
    assert client.delete("/api/strategies/ortalama-ustu", headers=other).status_code == 403
    assert load_strategy("ortalama-ustu")["name"] == "Ortalama üstü"
