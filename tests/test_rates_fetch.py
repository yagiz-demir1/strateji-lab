"""G-128: faiz dosyalarının kendiliğinden güncellenmesi (FRED ve BIS). Ağa çıkılmaz: kaynaklar sahte."""

from datetime import date

import pytest

from stratlab.data import rates_fetch
from stratlab.data.rates import load_rates

TODAY = date(2026, 12, 6)


def fred(code, rows):
    return f"observation_date,{code}\n" + "".join(f"{d},{v}\n" for d, v in rows)


def bis(rows):
    return "FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE\n" + "".join(f"D,TR,{d},{v}\n" for d, v in rows)


SOURCE = {
    "ECBDFR": fred("ECBDFR", [("2026-09-15", "2.25"), ("2026-09-16", "2.50"), ("2026-12-04", "2.50"),
                              ("2026-12-05", ".")]),
    "DFEDTARU": fred("DFEDTARU", [("2026-09-17", "4.00"), ("2026-12-10", "3.75"), ("2026-12-05", "")]),
    "DFEDTARL": fred("DFEDTARL", [("2026-09-17", "3.75"), ("2026-12-10", "3.50")]),
    "TR": bis([("2026-10-22", "37"), ("2026-10-23", "36"), ("2026-10-24", "NaN"), ("2026-11-27", "36"),
               ("2026-12-12", "34.5")]),
}


def fake_fetch(seen=None, source=SOURCE):
    def fetch(url):
        if seen is not None:
            seen.append(url)
        for key, text in source.items():
            if f"id={key}" in url or f"D.{key}?" in url:
                return text
        raise OSError(f"bilinmeyen adres: {url}")
    return fetch


@pytest.fixture
def folder(tmp_path):
    root = tmp_path / "faiz"
    root.mkdir()
    (root / "EUR.csv").write_text("date,annual_pct\n2014-06-11,-0.10\n2026-09-16,2.50\n", encoding="utf-8")
    (root / "USD.csv").write_text("date,annual_pct\n2025-12-11,3.625\n2026-09-17,3.875\n", encoding="utf-8")
    (root / "TRY.csv").write_text("date,annual_pct\n2026-01-23,37.00\n2026-10-23,36.00\n", encoding="utf-8")
    return root


def test_only_new_decisions_are_appended_and_old_lines_keep_their_text(folder):
    seen = []
    report = rates_fetch.update_rates(fake_fetch(seen), folder, today=TODAY)
    by = {entry["currency"]: entry for entry in report}
    assert by["EUR"]["status"] == "ayni" and by["EUR"]["added"] == 0 and by["EUR"]["notes"] == []
    assert by["USD"]["status"] == "guncellendi" and by["USD"]["added"] == 1
    assert by["TRY"]["status"] == "guncellendi" and by["TRY"]["added"] == 1
    assert (folder / "EUR.csv").read_text(encoding="utf-8") == "date,annual_pct\n2014-06-11,-0.10\n2026-09-16,2.50\n"
    assert (folder / "USD.csv").read_text(encoding="utf-8").endswith("2026-09-17,3.875\n2026-12-10,3.625\n")
    assert (folder / "TRY.csv").read_text(encoding="utf-8").endswith("2026-10-23,36.00\n2026-12-12,34.50\n")
    assert load_rates("TRY", folder).iloc[-1] == pytest.approx(34.5)
    bis_url = next(url for url in seen if "stats.bis.org" in url)
    assert "startPeriod=2025-10-23" in bis_url  # son dosya tarihinden bir yıl önce: son günün değeri de gelir
    again = rates_fetch.update_rates(fake_fetch(), folder, today=TODAY)
    assert [entry["status"] for entry in again] == ["ayni", "ayni", "ayni"]


def test_a_source_that_disagrees_on_the_last_file_day_is_reported(folder):
    source = {**SOURCE, "TR": bis([("2026-10-23", "35"), ("2026-11-27", "35")])}
    [entry] = [e for e in rates_fetch.update_rates(fake_fetch(source=source), folder, today=TODAY)
               if e["currency"] == "TRY"]
    assert entry["status"] == "ayni"
    assert entry["notes"] and "2026-10-23" in entry["notes"][0]


@pytest.mark.parametrize("source,message", [
    ({"TR": bis([("2026-12-01", "NaN")])}, "boş"),
    ({"TR": bis([("2026-12-01", "400")])}, "akla yatkın"),
    ({"TR": bis([("2026-09-01", "36")])}, "güncel değil"),
    ({"TR": "<html>bakım</html>"}, "TIME_PERIOD"),
    ({}, "OSError"),
])
def test_bad_sources_leave_the_file_unchanged_and_others_still_update(folder, source, message):
    before = (folder / "TRY.csv").read_text(encoding="utf-8")
    sources = {**{k: v for k, v in SOURCE.items() if k != "TR"}, **source}
    report = rates_fetch.update_rates(fake_fetch(source=sources), folder, today=TODAY)
    by = {entry["currency"]: entry for entry in report}
    assert by["TRY"]["status"] == "hata" and message in by["TRY"]["message"]
    assert (folder / "TRY.csv").read_text(encoding="utf-8") == before
    assert by["USD"]["status"] == "guncellendi"


def test_missing_file_is_created_from_the_source(tmp_path):
    root = tmp_path / "bos"
    root.mkdir()
    rates_fetch.update_rates(fake_fetch(), root, today=TODAY)
    assert (root / "EUR.csv").read_text(encoding="utf-8") == "date,annual_pct\n2026-09-15,2.25\n2026-09-16,2.50\n"


def test_main_prints_a_line_per_currency_and_fails_on_errors(folder, monkeypatch, capsys):
    without_tr = {k: v for k, v in SOURCE.items() if k != "TR"}
    real_update = rates_fetch.update_rates
    monkeypatch.setattr(rates_fetch, "update_rates",
                        lambda: real_update(fake_fetch(source=without_tr), folder, today=TODAY))
    assert rates_fetch.main() == 1
    out = capsys.readouterr().out
    assert "faiz EUR (FRED ECBDFR): ayni" in out and "faiz TRY (BIS WS_CBPOL D.TR): hata" in out
    monkeypatch.setattr(rates_fetch, "update_rates", lambda: real_update(fake_fetch(), folder, today=TODAY))
    assert rates_fetch.main() == 0


@pytest.mark.parametrize("value,text", [(36.0, "36.00"), (2.5, "2.50"), (3.875, "3.875"), (-0.1, "-0.10"),
                                        (0.125, "0.125")])
def test_format_matches_the_existing_files(value, text):
    assert rates_fetch.format_rate(value) == text
