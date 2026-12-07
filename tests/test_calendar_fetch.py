"""Ekonomik takvim kaynak okuyucuları (07.12): resmi sayfaların kayıtlı kopyalarıyla (tests/fixtures/takvim/)."""

import pytest

from takvim_kaynaklari import FOLDER, TODAY, fake_fetch
from vela.data import calendar, calendar_fetch as cf


def page(name):
    return (FOLDER / name).read_text(encoding="utf-8")


def test_central_bank_meeting_pages():
    fed = cf.parse_fed(page("fed_fomc.html"))
    assert {"2026-01-28", "2026-12-09", "2027-01-27"} <= set(fed) and len([d for d in fed if d[:4] == "2026"]) == 8
    ecb = cf.parse_ecb(page("ecb_takvim.html"))
    assert ecb[:2] == ["2026-12-17", "2027-02-04"]
    assert "2028-10-11" not in ecb and "2028-10-12" in ecb  # "(Day 1)" yazılmayan ilk gün alınmaz
    assert cf.parse_ecb_decisions(page("ecb_kararlar_2026.html"))[-1] == "2026-10-29"
    boe = cf.parse_boe(page("boe_mpc.html"))
    assert boe[:2] == ["2026-02-05", "2026-03-19"] and "2026-12-17" in boe and len(boe) == 16
    boj = cf.parse_boj(page("boj_mpm.html"))
    assert boj[:2] == ["2026-01-23", "2026-03-19"]  # iki günlük toplantının ikinci günü
    tcmb = cf.parse_tcmb(page("tcmb_takvim.html"))
    assert tcmb[:3] == ["2026-01-22", "2026-03-12", "2026-04-22"] and "2027-01-21" in tcmb


def test_meeting_parsers_reject_changed_pages():
    with pytest.raises(ValueError):
        cf.parse_tcmb("<html>bakım</html>")
    with pytest.raises(ValueError):
        cf.parse_fed("<h4>2026 FOMC Meetings</h4>")


def test_release_calendars():
    assert cf.parse_fred_calendar(page("fred_istihdam_2026.html"))[0] == ("2026-01-09", "07:30")
    flash = cf.parse_ical_dates(page("eurostat_takvim.ics"), "Flash estimate inflation euro area")
    assert "2026-12-01" in flash
    assert cf.parse_ons_latest(page("ons_son.html")) == ("2026-10", "2026-11-18", "2026-12-16")
    assert ("2026-09", "2026-10-21") in cf.parse_ons_previous(page("ons_onceki.html"))


def test_times_are_converted_to_utc_with_daylight_saving():
    assert cf.to_utc("2026-07-14", "07:30", "America/Chicago") == "12:30"
    assert cf.to_utc("2026-12-10", "07:30", "America/Chicago") == "13:30"
    assert cf.to_utc("2026-12-10", "14:00", "Europe/Istanbul") == "11:00"


def test_rate_after_decision_handles_delayed_effect_and_holds():
    series = {"2026-09-17": 1.0, "2026-09-18": 1.0, "2026-09-23": 1.0, "2026-09-24": 1.25, "2026-10-05": 1.25}
    assert cf.rate_after(series, "2026-09-18") == ("1.25", "1")  # BoJ: karar 6 gün sonra yürürlükte
    assert cf.rate_after({"2026-10-01": 3.875, "2026-10-30": 3.875}, "2026-10-15") == ("3.875", "3.875")  # sabit
    assert cf.rate_after({"2026-12-01": 36.0, "2026-12-05": 36.0}, "2026-12-04") == ("", "36")  # seri henüz yok


def test_values_from_series():
    index = {"2025-10": 100.0, "2026-10": 103.04}
    assert cf.yoy(index, "2026-10") == "3"
    assert cf.monthly_change({"2026-10": 159_000.0, "2026-11": 158_994.0}, "2026-11") == "-6"
    assert cf.yoy(index, "2026-11") == ""


def test_collect_builds_calendar_from_official_pages():
    rows, refreshed = cf.collect(fake_fetch(), TODAY, log=lambda _: None)
    assert refreshed == set(calendar.EVENTS)
    by_id = {r["id"]: r for r in rows}
    fed = by_id["fed_faiz:2026-12-09"]
    assert (fed["time_utc"], fed["actual"], fed["previous"]) == ("19:00", "", "3.875")  # 14:00 New York
    assert (by_id["tcmb_faiz:2026-10-22"]["actual"], by_id["tcmb_faiz:2026-10-22"]["previous"]) == ("36", "37")
    assert by_id["boj_faiz:2026-09-18"]["actual"] == "1.25"
    assert by_id["ecb_faiz:2026-10-29"]["actual"] == "2.5"  # geçmiş ECB kararı yıllık listeden
    cpi = by_id["us_tufe:2026-09"]
    assert (cpi["date"], cpi["time_utc"], cpi["actual"], cpi["previous"]) == ("2026-10-14", "12:30", "3.7", "3.4")
    assert by_id["us_istihdam:2026-11"]["actual"] == "-6" and by_id["us_issizlik:2026-11"]["actual"] == "4"
    uk = by_id["uk_tufe:2026-11"]
    assert (uk["date"], uk["time_utc"], uk["actual"]) == ("2026-12-16", "07:00", "")  # henüz açıklanmadı
    assert by_id["uk_tufe:2026-10"]["actual"] == "3.6"
    assert by_id["ea_tufe:2025-11"]["actual"] == "2.1"
    assert all(r["date"] >= cf.HISTORY_START for r in rows)


def test_update_keeps_old_rows_of_a_broken_source(tmp_path):
    path = tmp_path / "takvim.csv"
    assert cf.update(str(path), fetch=fake_fetch(), today=TODAY, log=lambda _: None) == 0
    before = [r for r in calendar.load(path) if r["event"] == "tcmb_faiz"]
    code = cf.update(str(path), fetch=fake_fetch(frozenset({"tcmb_takvim.html"})), today=TODAY, log=lambda _: None)
    assert code == 1  # bir kaynak okunamadı: iş akışı kırmızı olur
    after = calendar.load(path)
    assert [r for r in after if r["event"] == "tcmb_faiz"] == before
    assert any(r["event"] == "fed_faiz" for r in after)
