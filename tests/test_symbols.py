"""Sembol listesi modülü (G-062) için birim testler."""

from pathlib import Path
import pytest

from vela.data.symbols import load_symbols, get_symbol, select_symbols
from vela.data.universe import all_tickers, group_of
from vela.data.rates import currency_of

# Gerçek veri dosyasının yolu
REPO_ROOT = Path(__file__).resolve().parents[1]
REAL_SYMBOLS_PATH = REPO_ROOT / "veri" / "semboller.csv"


def test_load_symbols_real_file():
    """Depodaki gerçek sembol dosyasının okunabildiğini ve beklenen formatta olduğunu doğrular."""
    df = load_symbols()
    # G-073: endeks bileşenleri, emtialar, dövizler (veri/semboller_kaynak.md). G-080'den beri bileşenler otomatik
    # güncellendiği için sayı sabit değil; endeks sayıları tests/test_symbol_universe.py'de.
    assert len(df) >= 180
    expected_columns = {"symbol", "name", "group", "exchange", "currency", "asset_class", "sector", "indices", "timezone"}
    assert set(df.columns) == expected_columns
    assert (df.dtypes == object).all()  # Hepsi metin olarak okunmalı
    assert not df.isnull().any().any()  # Boş hücreler boş metin olmalı, NaN değil


def test_universe_consistency():
    """Evrendeki her sembolün listede doğru bilgilerle olduğunu doğrular."""
    df = load_symbols()
    symbols = df["symbol"].tolist()

    # 1. Bütün tickerlar listede var mı?
    for ticker in all_tickers():
        assert ticker in symbols
        # 2. Grup eşleşiyor mu?
        row = df[df["symbol"] == ticker].iloc[0]
        assert row["group"] == group_of(ticker)
        # 3. Hisse ve endekslerde para birimi rates.currency_of ile aynı mı?
        if row["asset_class"] in ["hisse", "endeks"]:
            assert row["currency"] == currency_of(ticker)


def test_select_symbols():
    """Sembol süzgeçlerinin doğru çalıştığını doğrular."""
    # Endeks süzgeci (BIST30)
    bist30 = select_symbols(index="BIST30")
    assert len(bist30) == 30
    assert all(s.endswith(".IS") for s in bist30)

    # Varlık türü süzgeci (emtia)
    emtia = select_symbols(asset_class="emtia")
    assert len(emtia) == 9
    assert "GC=F" in emtia

    # Grup süzgeci
    nasdaq_group = select_symbols(group="nasdaq")
    assert nasdaq_group == select_symbols(index="NASDAQ100")  # NASDAQ grubunda sadece NASDAQ-100 kıymetleri
    assert set(select_symbols(group="nyse")) == set(select_symbols(index="SP100")) - set(nasdaq_group)  # 07.12
    assert "AAPL" in nasdaq_group

    # Borsa süzgeci (DAX ve MDAX hisseleri + ^GDAXI ve ^MDAXI endeksleri; MDAX 07.12'de eklendi)
    dax_exchange = select_symbols(exchange="XETRA")
    assert len(dax_exchange) == len(select_symbols(index="DAX40")) + len(select_symbols(index="MDAX")) + 2 == 92
    assert {"^GDAXI", "^MDAXI"} <= set(dax_exchange)
    assert "^GDAXI" in dax_exchange

    # Kombine süzgeç (BIST 30'dan çıkan pay BIST 100 etiketiyle listede kalabilir, G-080)
    filtered = select_symbols(asset_class="hisse", group="bist")
    assert set(select_symbols(index="BIST30")) <= set(filtered)
    assert len(filtered) >= 30
    assert "THYAO.IS" in filtered

    # Sonuçlar dosyadaki sırayla mı?
    all_list = select_symbols()
    df = load_symbols()
    assert all_list == df["symbol"].tolist()


def test_get_symbol():
    """Sembol detaylarının doğru alındığını doğrular."""
    thyao = get_symbol("THYAO.IS")
    assert thyao["name"] == "Türk Hava Yolları"
    assert thyao["currency"] == "TRY"
    assert "BIST30" in thyao["indices"]

    with pytest.raises(KeyError):
        get_symbol("GEÇERSİZ_TICKER")


def test_env_variable_path(tmp_path, monkeypatch):
    """VELA_SEMBOL_DOSYASI ortam değişkeninin doğru dosyayı seçtiğini doğrular."""
    custom_path = tmp_path / "ozel_semboller.csv"
    content = "symbol,name,group,exchange,currency,asset_class,sector,indices,timezone\n"
    content += "TEST.IS,Test,bist,BIST,TRY,hisse,Test,BIST100,Europe/Istanbul\n"
    custom_path.write_text(content, encoding="utf-8")

    monkeypatch.setenv("VELA_SEMBOL_DOSYASI", str(custom_path))
    df = load_symbols()
    assert len(df) == 1
    assert df.iloc[0]["symbol"] == "TEST.IS"


def test_validation_errors(tmp_path):
    """Doğrulama hatalarını (ValueError) doğrular."""
    base_header = "symbol,name,group,exchange,currency,asset_class,sector,indices,timezone\n"

    # 1. Eksik sütun
    p1 = tmp_path / "missing_col.csv"
    p1.write_text("symbol,name\nABC,Name", encoding="utf-8")
    with pytest.raises(ValueError, match="Eksik sütun"):
        load_symbols(path=p1)

    # 2. Tekrar eden sembol
    p2 = tmp_path / "duplicate.csv"
    rows = base_header + "A,N,g,e,USD,hisse,s,i,z\n" + "A,N2,g,e,USD,hisse,s,i,z\n"
    p2.write_text(rows, encoding="utf-8")
    with pytest.raises(ValueError, match="A sembolü birden fazla kez"):
        load_symbols(path=p2)

    # 3. Geçersiz para birimi
    p3 = tmp_path / "invalid_ccy.csv"
    rows = base_header + "A,N,g,e,XXX,hisse,s,i,z\n"  # GBP ve JPY 07.12'den beri geçerli
    p3.write_text(rows, encoding="utf-8")
    with pytest.raises(ValueError, match="Geçersiz para birimi"):
        load_symbols(path=p3)

    # 4. Geçersiz varlık sınıfı
    p4 = tmp_path / "invalid_class.csv"
    rows = base_header + "A,N,g,e,USD,kripto,s,i,z\n"
    p4.write_text(rows, encoding="utf-8")
    with pytest.raises(ValueError, match="Geçersiz varlık sınıfı"):
        load_symbols(path=p4)
