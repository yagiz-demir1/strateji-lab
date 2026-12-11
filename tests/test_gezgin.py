"""G-380: Sektör gezgini (Piyasa bakışı → Sektör gezgini): ülke → endeks/sektör → şirket."""

from fastapi.testclient import TestClient

from vela.data.explorer import explorer_tree
from vela.data.symbols import load_symbols
from vela.web.app import create_app

HEADER = "symbol,name,group,exchange,currency,asset_class,sector,indices,timezone"
ROWS = [
    "AAA.IS,Zeta,bist,BIST,TRY,hisse,Banka,BIST30;BIST100,Europe/Istanbul",
    "BBB.IS,alfa,bist,BIST,TRY,hisse,Enerji,BIST100,Europe/Istanbul",
    "CCC.IS,Beta,bist,BIST,TRY,hisse,,,Europe/Istanbul",
    "XU100.IS,BIST 100 endeksi,endeksler,BIST,TRY,endeks,,,Europe/Istanbul",
    "XBANK.IS,BIST Banka endeksi,endeksler,BIST,TRY,endeks,,,Europe/Istanbul",
    "MSFT,Microsoft,nasdaq,NASDAQ,USD,hisse,Yazılım,NASDAQ100;SP100,America/New_York",
    "JPM,JPMorgan,nyse,NYSE,USD,hisse,Banka,SP100;YENI,America/New_York",
    "^GSPC,S&P 500 endeksi,endeksler,SNP,USD,endeks,,,America/New_York",
    "^VIX,VIX,endeksler,CBOE,USD,endeks,,,America/Chicago",
    "GC=F,Altın,emtia,COMEX,USD,emtia,Değerli metal,,America/New_York",
]


def small_list(tmp_path):
    path = tmp_path / "semboller.csv"
    path.write_text("\n".join([HEADER, *ROWS]) + "\n", encoding="utf-8")
    return path


def country(tree, key):
    return next(item for item in tree["countries"] if item["key"] == key)


def test_country_has_indices_with_sub_index_and_sorted_companies(tmp_path):
    tree = explorer_tree(small_list(tmp_path))
    assert [c["key"] for c in tree["countries"]] == ["tr", "us", "de", "uk", "jp"]
    tr = country(tree, "tr")
    assert tr["name"] == "Türkiye" and tr["count"] == 3
    assert [c["name"] for c in tr["companies"]] == ["alfa", "Beta", "Zeta"]  # büyük/küçük harf ayırmadan
    assert next(c for c in tr["companies"] if c["symbol"] == "CCC.IS")["sector"] == "Diğer"
    indices = {i["key"]: i for i in tr["indices"]}
    assert indices["BIST100"] == {"key": "BIST100", "name": "BIST 100", "symbol": "XU100.IS", "count": 2,
                                  "parent": None}
    assert indices["BIST30"]["parent"] == "BIST100" and indices["BIST30"]["count"] == 1
    assert "XBANK.IS" not in indices  # sektör endeksi sektörün yanında
    assert tr["sector_indices"] == {"Banka": "XBANK.IS"}


def test_us_joins_both_exchanges_and_lists_chart_only_indices(tmp_path):
    us = country(explorer_tree(small_list(tmp_path)), "us")
    assert {c["symbol"] for c in us["companies"]} == {"MSFT", "JPM"}  # NASDAQ + NYSE tek ülke
    indices = {i["key"]: i for i in us["indices"]}
    assert indices["SP100"]["count"] == 2 and indices["SP100"]["parent"] is None
    assert indices["NASDAQ100"]["parent"] is None  # üyeleri S&P 100'ün içinde ama alt endeksi değil
    assert indices["^GSPC"] == {"key": "^GSPC", "name": "S&P 500", "symbol": "^GSPC", "count": 0,
                                "parent": None}
    assert "^VIX" not in indices  # ülkesi olmayan endeks (CBOE) yok
    assert indices["YENI"] == {"key": "YENI", "name": "YENI", "symbol": None, "count": 1, "parent": None}


def test_sp500_tag_makes_its_index_a_member_index(tmp_path):
    """S&P 500 üye listesi gelince (#338) ^GSPC üyeli endeks olur; sadece grafik satırı tekrar etmez. Liste yarım
    etiketliyken bile (burada tek üye) S&P 100, S&P 500'ün alt endeksi kalır."""
    path = small_list(tmp_path)
    path.write_text(path.read_text(encoding="utf-8").replace("SP100;YENI", "SP100;SP500"), encoding="utf-8")
    us = country(explorer_tree(path), "us")
    sp500 = [i for i in us["indices"] if i["symbol"] == "^GSPC"]
    assert sp500 == [{"key": "SP500", "name": "S&P 500", "symbol": "^GSPC", "count": 1, "parent": None}]
    assert next(i for i in us["indices"] if i["key"] == "SP100")["parent"] == "SP500"


def test_real_list_every_stock_is_in_one_country():
    """Gerçek sembol listesi: her hisse tek ülkede; BIST 30 BIST 100'ün alt endeksi."""
    table = load_symbols()
    tree = explorer_tree()
    symbols = [c["symbol"] for item in tree["countries"] for c in item["companies"]]
    assert len(symbols) == len(set(symbols)) == int((table["asset_class"] == "hisse").sum())
    tr = {i["key"]: i for i in country(tree, "tr")["indices"]}
    assert tr["BIST30"]["parent"] == "BIST100"
    for item in tree["countries"]:
        for index in item["indices"]:
            assert index["count"] > 0 or index["symbol"], index


def test_explorer_api():
    client = TestClient(create_app())
    response = client.get("/api/explorer")
    assert response.status_code == 200
    assert country(response.json(), "de")["name"] == "Almanya"
