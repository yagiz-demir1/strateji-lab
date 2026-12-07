"""G-073: Sembol evreni (BIST 30, DAX 40, NASDAQ-100 bileşenleri, emtialar, dövizler).

Sayılar veri/semboller_kaynak.md'deki kaynaklara göredir. G-080'den beri bileşenler haftalık otomatik kontrolle
güncellenir; bu yüzden testler sabit liste değil, kuralları sınar (endeks_guncelle.py'deki akıl kontrolüyle aynı).
"""

from pathlib import Path

from vela.data.symbols import load_symbols, select_symbols

SOURCE_NOTE = Path(__file__).resolve().parents[1] / "veri" / "semboller_kaynak.md"
# NASDAQ-100: 100 şirket; birden fazla hisse sınıfı olan şirketler (GOOGL, GOOG) ayrı sayılır.
NASDAQ100_RANGE = (100, 110)


def test_index_member_counts():
    assert len(select_symbols(index="BIST30")) == 30
    assert len(select_symbols(index="DAX40")) == 40
    low, high = NASDAQ100_RANGE
    assert low <= len(select_symbols(index="NASDAQ100")) <= high


def test_total_and_no_duplicates():
    df = load_symbols()
    assert len(df) >= 180
    assert not df["symbol"].duplicated().any()


def test_bist_dax_nasdaq_conventions():
    df = load_symbols().set_index("symbol")
    for symbol in select_symbols(index="BIST30"):
        row = df.loc[symbol]
        assert symbol.endswith(".IS"), symbol
        assert (row["currency"], row["timezone"], row["exchange"]) == ("TRY", "Europe/Istanbul", "BIST"), symbol
    for symbol in select_symbols(index="DAX40"):
        row = df.loc[symbol]
        assert symbol.endswith(".DE"), symbol
        assert (row["currency"], row["timezone"], row["exchange"]) == ("EUR", "Europe/Berlin", "XETRA"), symbol
    for symbol in select_symbols(index="NASDAQ100"):
        row = df.loc[symbol]
        assert "." not in symbol and "=" not in symbol, symbol
        assert (row["currency"], row["timezone"], row["exchange"]) == ("USD", "America/New_York", "NASDAQ"), symbol


def test_every_stock_has_turkish_name_and_sector():
    df = load_symbols()
    stocks = df[df["asset_class"] == "hisse"]
    assert (stocks["name"].str.strip() != "").all()
    assert (stocks["sector"].str.strip() != "").all()


def test_commodities_fx_and_main_indices():
    commodities = select_symbols(asset_class="emtia")
    assert len(commodities) >= 8
    # altın, gümüş, WTI, Brent, doğalgaz, bakır, buğday, mısır
    assert {"GC=F", "SI=F", "CL=F", "BZ=F", "NG=F", "HG=F", "ZW=F", "ZC=F"} <= set(commodities)

    fx = select_symbols(asset_class="doviz")
    assert len(fx) >= 5
    assert {"USDTRY=X", "EURTRY=X", "EURUSD=X"} <= set(fx)
    assert all(symbol.endswith("=X") for symbol in fx)

    assert {"XU100.IS", "XU030.IS", "^GDAXI", "^NDX", "^GSPC"} <= set(select_symbols(asset_class="endeks"))


def test_source_note_names_each_list_and_current_counts():
    text = SOURCE_NOTE.read_text(encoding="utf-8")
    for name in ("BIST 30", "DAX 40", "NASDAQ-100"):
        assert name in text
    # Otomatik bölümdeki sayılar listeyle aynı olmalı (endeks_guncelle.py ikisini birlikte yazar).
    assert f"BIST 30 = {len(select_symbols(index='BIST30'))} pay" in text
    assert f"DAX 40 = {len(select_symbols(index='DAX40'))} pay" in text
    assert f"NASDAQ-100 = {len(select_symbols(index='NASDAQ100'))} menkul kıymet" in text
    assert "2026" in text


# --- 07.12: liste genişletmenin ilk adımı: ek endeksler ve USD/JPY -------------------------------------

EXTRA_INDICES = {"^DJI": "USD", "^RUT": "USD", "^VIX": "USD", "DX-Y.NYB": "USD", "^STOXX50E": "EUR",
                 "^MDAXI": "EUR", "^FTSE": "GBP", "^N225": "JPY", "XBANK.IS": "TRY"}


def test_extra_indices_and_usdjpy_are_in_the_catalog():
    df = load_symbols().set_index("symbol")
    for symbol, currency in EXTRA_INDICES.items():
        row = df.loc[symbol]
        assert (row["asset_class"], row["group"], row["currency"]) == ("endeks", "endeksler", currency), symbol
        assert row["name"].strip() and row["timezone"].strip()
    assert df.loc["JPY=X", "asset_class"] == "doviz" and df.loc["JPY=X", "currency"] == "JPY"


def test_catalog_currency_matches_currency_rule_for_every_stock_and_index():
    """Toplu çalıştırma para birimini koddan (`currency_of`), web arayüzü katalogdan okur: ikisi aynı olmalı."""
    from vela.data.rates import currency_of

    df = load_symbols()
    for _, row in df[df["asset_class"].isin(["hisse", "endeks"])].iterrows():
        assert currency_of(row["symbol"]) == row["currency"], row["symbol"]
    assert currency_of("VOD.L") == "GBP" and currency_of("7203.T") == "JPY"  # Londra ve Tokyo hisseleri


def test_usd_conversion_knows_every_catalog_currency():
    from vela.web.assumptions import FX_SYMBOLS

    df = load_symbols()
    for currency in set(df["currency"]) - {"USD"}:
        assert currency in FX_SYMBOLS, currency
        assert FX_SYMBOLS[currency][0] in set(df["symbol"])
    assert FX_SYMBOLS["JPY"] == ("JPY=X", True)  # USD/JPY: 1 yen = 1 / kur dolar


def test_us_treasury_yields_are_a_separate_asset_class():
    """07.12: ABD tahvil getirileri (yüzde olarak getiri; fiyat değil) ayrı varlık sınıfı ve grup."""
    df = load_symbols().set_index("symbol")
    assert select_symbols(asset_class="tahvil") == ["^IRX", "^FVX", "^TNX", "^TYX"]  # vadeye göre sıralı
    assert select_symbols(group="tahvil") == select_symbols(asset_class="tahvil")
    for symbol in select_symbols(asset_class="tahvil"):
        assert df.loc[symbol, "currency"] == "USD" and "getirisi" in df.loc[symbol, "name"]
