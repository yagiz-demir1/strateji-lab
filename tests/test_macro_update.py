"""G-118: makro serileri güncelleyen betik (sahte kaynak; ağa çıkılmaz)."""

import pandas as pd
import pytest

from stratlab.data import macro
from stratlab.data.macro_update import normalize_header, update_all

CATALOG = ("name,title,unit,frequency,source,fred_id,lag_days,currency\n"
           "cpi_us,ABD TÜFE,endeks,aylik,BLS,CPIAUCSL,45,USD\n"
           "tufe_tr,Türkiye TÜFE,endeks,aylik,OECD,TURCPIALLMINMEI,45,TRY\n"
           "elle,Elle girilen,endeks,aylik,yok,,0,USD\n")
US = "observation_date,CPIAUCSL\n2024-01-01,308.417\n2024-02-01,310.326\n2024-03-01,.\n"
TR = "DATE,TURCPIALLMINMEI\n2024-01-01,1984.02\n2024-02-01,2074.11\n"  # eski başlık biçimi


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "seriler.csv").write_text(CATALOG, encoding="utf-8")
    return tmp_path


def test_update_writes_series_with_publication_lag(folder):
    texts = {"CPIAUCSL": US, "TURCPIALLMINMEI": TR}
    report = update_all(fetch=texts.__getitem__, folder=folder)
    assert [(e["name"], e["status"], e["rows"], e["last_period"]) for e in report] == [
        ("cpi_us", "guncellendi", 2, "2024-02-01"), ("tufe_tr", "guncellendi", 2, "2024-02-01")]  # fred_id'siz satır yok
    frame = macro.load_series("cpi_us", macro_dir=folder)
    assert frame["value"].tolist() == [308.417, 310.326]
    assert frame["published"].tolist() == list(pd.to_datetime(["2024-02-15", "2024-03-17"]))  # dönem + 45 gün
    assert macro.load_series("tufe_tr", macro_dir=folder)["value"].iloc[-1] == 2074.11  # "DATE" başlığı da okunur
    again = update_all(fetch=texts.__getitem__, folder=folder)
    assert [e["status"] for e in again] == ["ayni", "ayni"]


def test_bad_source_keeps_the_old_file_and_other_series_continue(folder):
    update_all(fetch={"CPIAUCSL": US, "TURCPIALLMINMEI": TR}.__getitem__, folder=folder)
    before = (folder / "cpi_us.csv").read_text(encoding="utf-8")

    def broken(fred_id):
        if fred_id == "CPIAUCSL":
            return "<html>Too many requests</html>"
        return TR + "2024-03-01,2139.47\n"

    report = update_all(fetch=broken, folder=folder)
    assert report[0]["status"] == "hata" and "FRED" in report[0]["message"]
    assert (folder / "cpi_us.csv").read_text(encoding="utf-8") == before
    assert report[1]["status"] == "guncellendi" and report[1]["rows"] == 3


@pytest.mark.parametrize("text, message", [
    ("observation_date,CPIAUCSL\n2024-01-01,308.417\n", "kısa"),          # eskisinden az satır
    ("observation_date,CPIAUCSL\n2024-01-01,.\n", "boş"),                  # hiç değer yok
    ("observation_date,CPIAUCSL\n2024-01-01,308.4\n2024-02-01,0\n", "pozitif"),
])
def test_suspicious_data_is_not_written(folder, text, message):
    update_all(fetch={"CPIAUCSL": US, "TURCPIALLMINMEI": TR}.__getitem__, folder=folder)
    before = (folder / "cpi_us.csv").read_text(encoding="utf-8")
    report = update_all(fetch={"CPIAUCSL": text, "TURCPIALLMINMEI": TR}.__getitem__, folder=folder)
    assert report[0]["status"] == "hata" and message in report[0]["message"]
    assert (folder / "cpi_us.csv").read_text(encoding="utf-8") == before


def test_network_error_is_reported_not_raised(folder):
    def offline(fred_id):
        raise OSError("ağ yok")

    report = update_all(fetch=offline, folder=folder)
    assert [e["status"] for e in report] == ["hata", "hata"] and "ağ yok" in report[0]["message"]
    assert not (folder / "cpi_us.csv").exists()


def test_normalize_header():
    assert normalize_header("DATE,X\n2024-01-01,1\n") == "observation_date,X\n2024-01-01,1\n"
    assert normalize_header(US) == US


def test_repository_catalog_is_valid():
    """Depodaki katalog okunur, adlar geçerli, her FRED serisinin gecikmesi ve para birimi var."""
    from pathlib import Path

    catalog = pd.read_csv(Path(__file__).resolve().parents[1] / "veri" / "makro" / "seriler.csv", dtype=str).fillna("")
    assert {"name", "title", "unit", "frequency", "source", "fred_id", "lag_days", "currency"} <= set(catalog.columns)
    assert catalog["name"].str.fullmatch(r"[a-z0-9_]{1,40}").all() and catalog["name"].is_unique
    with_source = catalog[catalog["fred_id"] != ""]
    assert (with_source["lag_days"].astype(int) >= 30).all()  # aylık veri: yayın gecikmesi en az bir ay
    assert set(with_source["currency"]) <= {"USD", "TRY", "EUR"}
