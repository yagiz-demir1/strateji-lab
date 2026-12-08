"""olcum.py testleri. Çalıştırma: python -m pytest .github/ajan -q"""

from datetime import datetime, timezone

import olcum

AGENT = {"author": {"login": "github-actions[bot]"}, "commit": {"author": {"name": "github-actions[bot]"}}, "parents": [{}]}
REVIEW = {"author": {"login": "claude"}, "commit": {"author": {"name": "Claude"}}, "parents": [{}]}
MERGE_MAIN = {"author": {"login": "claude"}, "commit": {"author": {"name": "Claude"}}, "parents": [{}, {}]}
BODY = "Özet\n\n## Ajan çalışması\n- Model: gemini-flash-latest; 3 istek, 1,000 girdi ve 200 çıktı token'ı; 0 düzeltme denemesi.\n"

OLCUM = """# Haftalık ölçüm

| Hafta | Açılan öneri | Testi geçen | Değiştirmeden birleşen | Küçük düzeltmeyle birleşen | Reddedilen | Not |
| --- | --- | --- | --- | --- | --- | --- |
| 23–29.11.2026 (1. hafta) | 58 | 58 | 34 | 23 | 1 | Elle yazılan not. |

## Karar kapıları
"""


def pull(number, merged=True, state="closed", body=BODY):
    return {"number": number, "state": state, "body": body, "created_at": "2026-11-30T08:00:00Z",
            "merged_at": "2026-11-30T10:30:00Z" if merged else None}


def test_classify_separates_unchanged_fixed_rejected_open():
    assert olcum.classify(pull(1), [AGENT]).state == "degismeden"
    assert olcum.classify(pull(2), [AGENT, MERGE_MAIN]).state == "degismeden"  # main'den birleştirme düzeltme değil
    fixed = olcum.classify(pull(3), [AGENT, MERGE_MAIN, REVIEW], fix_lines=42)
    assert (fixed.state, fixed.fix_lines) == ("duzeltmeli", 42)
    # Sadece not dosyalarına dokunan inceleme commit'i (düzeltilen kod satırı 0) düzeltme sayılmaz.
    assert olcum.classify(pull(6), [AGENT, REVIEW], fix_lines=0).state == "degismeden"
    assert olcum.classify(pull(4, merged=False), [AGENT]).state == "reddedildi"
    assert olcum.classify(pull(5, merged=False, state="open"), [AGENT]).state == "acik"


def test_classify_reads_requests_model_and_merge_time():
    stats = olcum.classify(pull(1), [AGENT])
    assert stats.requests == 3
    assert stats.model == "gemini-flash-latest"
    assert stats.hours_to_merge == 2.5


def test_table_row_counts_columns_and_notes():
    stats = olcum.WeekStats(pulls=[
        olcum.classify(pull(1), [AGENT]),
        olcum.classify(pull(2), [AGENT, REVIEW], fix_lines=10),
        olcum.classify(pull(3, merged=False), [AGENT]),
        olcum.classify(pull(4, merged=False, state="open"), [AGENT]),
    ], runs_ok=4, runs_failed=1)
    row = olcum.table_row("30.11–06.12.2026 (2. hafta)", stats)
    cells = [c.strip() for c in row.strip("|").split("|")]
    assert cells[:6] == ["30.11–06.12.2026 (2. hafta)", "4", "4", "1", "1 (≤10 satır: 1)", "1"]
    assert "Otomatik ölçüm" in cells[6]
    assert "1 öneri hâlâ açık" in cells[6]
    assert "ajan çalışması: 5 (başarılı 4, başarısız 1)" in cells[6]


def test_week_span_handles_month_change():
    start = datetime(2026, 11, 30, tzinfo=timezone.utc)
    assert olcum.week_span(start, datetime(2026, 12, 6, tzinfo=timezone.utc)) == "30.11–06.12.2026"
    assert olcum.week_span(datetime(2026, 12, 7, tzinfo=timezone.utc),
                           datetime(2026, 12, 13, tzinfo=timezone.utc)) == "07–13.12.2026"


def test_insert_row_appends_and_replaces_only_automatic_rows():
    row = "| 30.11–06.12.2026 (2. hafta) | 5 | 5 | 3 | 2 | 0 | Otomatik ölçüm. |"
    text, changed = olcum.insert_row(OLCUM, row)
    assert changed
    assert text.index("(1. hafta)") < text.index("(2. hafta)") < text.index("## Karar kapıları")
    assert len(olcum.data_rows(text)) == 2
    newer = row.replace("| 5 | 5 |", "| 6 | 6 |")
    text2, changed2 = olcum.insert_row(text, newer)
    assert changed2 and "| 6 | 6 |" in text2 and len(olcum.data_rows(text2)) == 2
    manual_week = "| 23–29.11.2026 (1. hafta) | 1 | 1 | 1 | 0 | 0 | Otomatik ölçüm. |"
    assert olcum.insert_row(OLCUM, manual_week) == (OLCUM, False)  # elle yazılmış satıra dokunulmaz


def test_table_row_counts_each_model_of_a_pull():
    stats = olcum.WeekStats(pulls=[
        olcum.classify(pull(1, body="- Model: a, b; 2 istek"), [AGENT]),
        olcum.classify(pull(2, body="- Model: a; 1 istek"), [AGENT]),
    ])
    assert "modeller: a 2, b 1" in olcum.table_row("x", stats)


def test_week_window_is_the_calendar_week_even_when_the_run_is_late():
    # Pazar akşamı zamanında çalışma ve ertesi gece gecikmeli çalışma aynı haftayı ölçer (#104: gecikme pencereyi
    # kaydırmış, elle yazılmış 1. haftayla 6 günü çakışan satır açılmıştı).
    on_time = datetime(2026, 11, 29, 20, 43, tzinfo=timezone.utc)  # pazar
    late = datetime(2026, 11, 30, 2, 13, tzinfo=timezone.utc)  # pazartesi gecesi
    for now in (on_time, late):
        since, until = olcum.week_window(now)
        assert since == datetime(2026, 11, 23, tzinfo=timezone.utc)  # pazartesi 00:00
        assert until == datetime(2026, 11, 30, tzinfo=timezone.utc)  # sonraki pazartesi 00:00
        assert olcum.week_label_span(since, until) == "23–29.11.2026"


def test_week_window_mid_week_measures_the_last_finished_week():
    since, until = olcum.week_window(datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc))  # perşembe
    assert (since.day, until.day) == (23, 30)


def test_late_run_for_a_week_with_a_manual_row_changes_nothing():
    since, until = olcum.week_window(datetime(2026, 11, 30, 2, 13, tzinfo=timezone.utc))
    row = f"| {olcum.week_label_span(since, until)} (2. hafta) | 66 | 66 | 22 | 43 | 1 | Otomatik ölçüm. |"
    assert olcum.insert_row(OLCUM, row) == (OLCUM, False)


def test_collect_reads_every_page_of_pulls_and_runs(monkeypatch):
    since, until = datetime(2026, 11, 23, tzinfo=timezone.utc), datetime(2026, 11, 30, tzinfo=timezone.utc)

    def pull_item(number, created):
        return {"number": number, "state": "closed", "body": BODY, "created_at": created,
                "merged_at": created, "head": {"ref": "ajan/2026-11-24-1"}}

    page1 = [pull_item(300 - i, "2026-11-28T10:00:00Z") for i in range(100)]
    page2 = [pull_item(200 - i, "2026-11-25T10:00:00Z") for i in range(30)] + [
        pull_item(100 - i, "2026-11-20T10:00:00Z") for i in range(70)]  # 70'i haftadan önce
    runs1 = {"workflow_runs": [{"created_at": "2026-11-27T10:00:00Z", "status": "completed",
                                "conclusion": "success"}] * 100}
    runs2 = {"workflow_runs": [{"created_at": "2026-11-24T10:00:00Z", "status": "completed",
                                "conclusion": "failure"}] * 7}
    asked = []

    def fake(path, attempts=3):
        asked.append(path)
        if "/commits" in path:
            return [AGENT]
        if "/pulls?" in path:
            return {"1": page1, "2": page2}.get(path.rsplit("page=", 1)[1], [])
        return {"1": runs1, "2": runs2}.get(path.rsplit("page=", 1)[1], {"workflow_runs": []})

    monkeypatch.setattr(olcum, "gh_json", fake)
    stats = olcum.collect("kisi/depo", since, until)
    assert len(stats.pulls) == 130
    assert (stats.runs_ok, stats.runs_failed) == (100, 7)
    assert not any("page=3" in p and "/pulls?" in p for p in asked)  # haftadan eskiye gelince durur


def test_gh_json_reads_one_page_of_workflow_runs(monkeypatch):
    # 07.12: ajan çalışmaları 100'ü geçince `gh api --paginate --slurp` sayfaları liste olarak döndürüyordu ve
    # collect() `batch.get` ile çöküyordu. Sayfalamayı collect() kendisi yapar; gh_json tek sayfa okur.
    import json as _json
    import subprocess as _subprocess

    page = {"total_count": 250, "workflow_runs": [{"conclusion": "success"}] * 100}
    called = []

    def fake_run(cmd, capture_output, text):
        called.append(cmd)
        return _subprocess.CompletedProcess(cmd, 0, stdout=_json.dumps(page), stderr="")

    monkeypatch.setattr(olcum.subprocess, "run", fake_run)
    got = olcum.gh_json("repos/k/d/actions/workflows/ajan.yml/runs?per_page=100&page=1")
    assert got == page
    assert "--paginate" not in called[0]
