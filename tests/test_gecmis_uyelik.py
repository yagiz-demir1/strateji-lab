"""G-361/G-362: tek seferlik geçmiş üyelik dönüştürücüsü (`araclar/gecmis_uyelik.py`)."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("gecmis_uyelik", ROOT / "araclar" / "gecmis_uyelik.py")
gu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gu)

HISTORY = '''date,tickers
1996-01-02,"AAA,BBB,BRK.B"
2001-03-05,"AAA,BRK.B,CCC"
2010-07-01,"BRK.B,CCC,DDD"
'''

DAX_PAGE = """<table><tr><th>Datum</th><th>Ausgeschiedene<br>Unternehmen</th><th>Aufgenommene<br>Unternehmen</th>
<th>Ursache</th></tr>
<tr><td>03.09.1990</td><td>Nixdorf</td><td>Preussag</td><td>x</td></tr>
<tr><td rowspan="2">22.09.2025</td><td>Porsche AG</td><td>GEA Group</td><td>[1]</td></tr>
<tr><td>Sartorius</td><td>Scout24</td><td>[1]</td></tr>
<tr><td>16.09.2021</td><td></td><td>Vitesco</td><td></td></tr>
</table>"""


def test_sp500_events_are_differences_of_consecutive_lists():
    events = gu.sp500_events(HISTORY)
    assert events == [("2001-03-05", "BBB", "cikis"), ("2001-03-05", "CCC", "giris"),
                      ("2010-07-01", "AAA", "cikis"), ("2010-07-01", "DDD", "giris")]
    assert gu.sp500_last(HISTORY) == ("2010-07-01", {"BRK-B", "CCC", "DDD"})  # Yahoo biçimi
    assert gu.members_at_end(events, {"AAA", "BBB", "BRK-B"}) == {"BRK-B", "CCC", "DDD"}


def test_member_periods():
    events = gu.sp500_events(HISTORY)
    assert gu.member_periods(events, "AAA", "2026-12-11") == [("1990-01-01", "2010-07-01")]
    assert gu.member_periods(events, "CCC", "2026-12-11") == [("2001-03-05", "2026-12-11")]


def test_dax_table_merged_date_cells_and_old_rows():
    events, unknown = gu.dax_events(DAX_PAGE, gu._updater())
    assert unknown == []
    assert ("2025-09-22", "SRT3.DE", "cikis") in events and ("2025-09-22", "G24.DE", "giris") in events  # birleşik tarih
    assert ("2021-09-16", "VTSC.DE", "giris") in events
    assert not [e for e in events if e[0] < gu.DAX_HISTORY_START]  # 1990 satırı alınmaz


def test_unknown_dax_name_is_reported():
    page = DAX_PAGE.replace("Scout24", "Yeni Şirket AG")
    _, unknown = gu.dax_events(page, gu._updater())
    assert unknown == ["Yeni Şirket AG"]


def test_events_csv_keeps_old_rows_sorted_without_duplicates():
    old = "date,index,symbol,change\n2026-12-08,BIST30,X.IS,cikis\n"
    text = gu.events_csv(old, [("2001-03-05", "SP500", "CCC", "giris"), ("2001-03-05", "SP500", "CCC", "giris")])
    assert text.splitlines() == ["date,index,symbol,change", "2001-03-05,SP500,CCC,giris", "2026-12-08,BIST30,X.IS,cikis"]


def test_renamed_ticker_keeps_membership_and_old_code_disappears():
    """FB → META: geçmiş dosyası "FB çıktı, META girdi" der; Wikipedia META'nın eklenme gününü FB'ninki verir."""
    history = 'date,tickers\n1996-01-02,"AAA,BBB"\n2013-12-23,"AAA,BBB,FB"\n2022-06-09,"AAA,BBB,META"\n'
    last_day, last = gu.sp500_last(history)
    events, renamed, _ = gu.fix_renames_and_gap(gu.sp500_events(history), {"AAA", "BBB", "META"},
                                                {"META": "2013-12-23"}, last_day, last)
    assert events == [("2013-12-23", "META", "giris")] and renamed == ["FB→META (2022-06-09)"]


def test_changes_after_history_file_use_wikipedia_dates():
    history = 'date,tickers\n1996-01-02,"AAA,BBB"\n'
    events, _, _ = gu.fix_renames_and_gap([], {"AAA", "NEW"}, {"NEW": "2026-10-01", "AAA": "1990-01-01"},
                                          "1996-01-02", {"AAA", "BBB"})
    assert events == [("2026-10-01", "BBB", "cikis"), ("2026-10-01", "NEW", "giris")]


def test_exit_without_new_entry_is_recorded_today():
    """Geçmiş dosyasından sonra sadece çıkan varsa (giren yok) çıkış bugünle yazılır; eskiden hiç yazılmıyordu."""
    events, _, notes = gu.fix_renames_and_gap([], {"AAA"}, {"AAA": "1990-01-01"}, "1996-01-02", {"AAA", "BBB"},
                                              today="2026-12-11")
    assert events == [("2026-12-11", "BBB", "cikis")]
    assert "çıkış günü 2026-12-11" in notes[0]


def test_dax_name_without_yahoo_code_gets_a_placeholder():
    page = DAX_PAGE.replace("Sartorius", "Mannesmann")
    events, _ = gu.dax_events(page, gu._updater())
    assert ("2025-09-22", "KOD-YOK:Mannesmann", "cikis") in events
