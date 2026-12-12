"""G-427: jeopolitik risk endeksi (GPR, Caldara ve Iacoviello) günlük verisi. Ağa çıkılmaz: kaynak sahte."""

import io
from datetime import date

import numpy as np
import pandas as pd
import pytest

from vela.data import gpr

TODAY = date(2026, 12, 12)
PAGE = """<html><body>
<a href="gpr_files/data_gpr_export.xls">Monthly, Excel format</a>
<a href="gpr_files/data_gpr_daily_recent_20261207.xls">Excel format</a>
<a href='gpr_files/data_gpr_daily_recent_20261207.dta'>Stata format</a>
</body></html>"""


def stata(frame: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    frame.to_stata(buffer, write_index=False)
    return buffer.getvalue()


def source_frame(start="1998-12-25", end="2026-12-06") -> pd.DataFrame:
    days = pd.date_range(start, end, freq="D")
    base = 80 + 20 * np.sin(np.arange(len(days)) / 50)
    return pd.DataFrame({"DAY": days.strftime("%Y%m%d").astype(int), "N10D": 100, "GPRD": base,
                         "GPRD_ACT": base / 2, "GPRD_THREAT": base * 1.5, "date": days, "GPRD_MA7": base})


def fake(page=PAGE, frame=None, seen=None):
    data = stata(source_frame() if frame is None else frame)

    def fetch_text(url):
        if seen is not None:
            seen.append(url)
        return page

    def fetch_bytes(url):
        if seen is not None:
            seen.append(url)
        return data
    return fetch_text, fetch_bytes


# --- kaynak -------------------------------------------------------------------------------------------------------------


def test_daily_stata_link_is_found_on_the_page():
    assert gpr.find_link(PAGE) == "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent_20261207.dta"
    with pytest.raises(ValueError, match="bağlantısı"):
        gpr.find_link("<html><a href='gpr_files/data_gpr_export.xls'>x</a></html>")


def test_stata_file_becomes_dated_rows_with_three_indexes():
    frame = gpr.parse_stata(stata(source_frame("2026-11-30", "2026-12-06")))
    assert list(frame.columns) == ["gprd", "gprd_act", "gprd_threat"]
    assert frame.index[0] == pd.Timestamp("2026-11-30") and len(frame) == 7
    assert frame["gprd_threat"].iloc[0] == pytest.approx(frame["gprd"].iloc[0] * 1.5)
    without_date = source_frame("2026-11-30", "2026-12-06").drop(columns="date")  # sadece DAY (YYYYAAGG) varsa
    assert gpr.parse_stata(stata(without_date)).index[-1] == pd.Timestamp("2026-12-06")
    with pytest.raises(ValueError, match="GPRD_ACT"):
        gpr.parse_stata(stata(source_frame("2026-11-30", "2026-12-06").drop(columns="GPRD_ACT")))


def test_update_writes_rows_from_1999_and_second_run_changes_nothing(tmp_path):
    seen = []
    report = gpr.update(*fake(seen=seen), folder=tmp_path, today=TODAY)
    assert report["status"] == "guncellendi" and report["last_date"] == "2026-12-06"
    lines = (tmp_path / "gpr.csv").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "date,gprd,gprd_act,gprd_threat" and lines[1].startswith("1999-01-01,")
    assert lines[-1].startswith("2026-12-06,") and len(lines[1].split(",")[1].split(".")[1]) == 2  # iki ondalık
    assert seen == [gpr.PAGE_URL, "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent_20261207.dta"]
    assert gpr.update(*fake(), folder=tmp_path, today=TODAY)["status"] == "ayni"
    loaded = gpr.load(tmp_path)
    assert loaded.index[0] == pd.Timestamp("1999-01-01") and list(loaded.columns) == ["gprd", "gprd_act", "gprd_threat"]


@pytest.mark.parametrize("frame, message", [
    (source_frame(end="2026-10-01"), "güncel değil"),
    (source_frame().assign(GPRD=-1.0), "negatif"),
    (source_frame(start="2020-01-01"), "kısa"),
    (pd.concat([source_frame(), source_frame("2026-12-06", "2026-12-06")]), "aynı gün"),
])
def test_bad_source_leaves_the_file_unchanged(tmp_path, frame, message):
    gpr.update(*fake(), folder=tmp_path, today=TODAY)
    before = (tmp_path / "gpr.csv").read_text(encoding="utf-8")
    report = gpr.update(*fake(frame=frame), folder=tmp_path, today=TODAY)
    assert report["status"] == "hata" and message in report["message"]
    assert (tmp_path / "gpr.csv").read_text(encoding="utf-8") == before


def test_main_prints_one_line_and_fails_on_error(tmp_path, monkeypatch, capsys):
    real = gpr.update
    monkeypatch.setattr(gpr, "update", lambda: real(*fake(), folder=tmp_path, today=TODAY))
    assert gpr.main() == 0
    assert "jeopolitik risk endeksi (GPR): guncellendi" in capsys.readouterr().out
    monkeypatch.setattr(gpr, "update", lambda: real(*fake(page="<html></html>"), folder=tmp_path, today=TODAY))
    assert gpr.main() == 1
    assert "hata" in capsys.readouterr().out


# --- olay gününe hizalama --------------------------------------------------------------------------------------------------


def _file(tmp_path, rows):
    text = "date,gprd,gprd_act,gprd_threat\n" + "".join(f"{d},{v},{v / 2},{v * 2}\n" for d, v in rows)
    (tmp_path / "gpr.csv").write_text(text, encoding="utf-8")


def test_paper_of_the_next_day_is_written_on_the_event_day(tmp_path):
    """Gazete günü D, bir önceki günün olaylarını yazar: D'nin değeri D−1 iş gününe yazılır. Pazar ve pazartesi
    gazeteleri (hafta sonu olayları) kullanılmaz; ertesi günün gazetesi henüz yoksa değer boştur."""
    _file(tmp_path, [("2026-12-01", 100), ("2026-12-02", 110), ("2026-12-03", 120), ("2026-12-04", 130),
                     ("2026-12-05", 140), ("2026-12-06", 900), ("2026-12-07", 800), ("2026-12-08", 150)])
    days = pd.bdate_range("2026-11-30", "2026-12-08")  # pzt 30.11 … sal 08.12
    out = gpr.on_event_days(days, tmp_path)
    assert list(out.columns) == ["jeopolitik:gpr", "jeopolitik:gpr_eylem", "jeopolitik:gpr_tehdit"]
    assert out["jeopolitik:gpr"].tolist()[:6] == [100.0, 110.0, 120.0, 130.0, 140.0, 150.0]  # cuma ← cumartesi gazetesi
    assert np.isnan(out["jeopolitik:gpr"].iloc[6])  # salı 08.12: çarşamba gazetesi henüz yok
    assert out["jeopolitik:gpr_eylem"].iloc[0] == 50.0 and out["jeopolitik:gpr_tehdit"].iloc[0] == 200.0


def test_missing_file_gives_empty_columns(tmp_path):
    out = gpr.on_event_days(pd.bdate_range("2026-12-01", periods=3), tmp_path)
    assert out.isna().all().all() and len(out) == 3
    assert gpr.load(tmp_path).empty
