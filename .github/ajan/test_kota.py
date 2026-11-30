"""kota.py testleri. Çalıştırma: python -m pytest .github/ajan -q"""

import json
from datetime import datetime, timezone

import kota


def utc(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def stat(ok=0, busy=0, full=False, last=""):
    return {"ok": ok, "busy": busy, "full": full, "last": last}


def test_quota_day_switches_at_pacific_midnight_which_is_nine_in_berlin_in_winter():
    assert kota.quota_day(utc("2026-11-30T07:59:00")) == "2026-11-29"
    assert kota.quota_day(utc("2026-11-30T08:00:00")) == "2026-11-30"


def test_reset_time_is_next_pacific_midnight_shown_in_berlin_time():
    reset = kota.reset_time("2026-11-30")
    assert (reset.day, reset.month, reset.hour, reset.minute) == (1, 12, 9, 0)
    summer = kota.reset_time("2026-07-01")  # yaz saati: Berlin 09:00 yine (ikisi de yaz saatinde)
    assert (summer.day, summer.hour) == (2, 9)


def test_merge_adds_runs_of_the_same_day():
    now = utc("2026-11-30T12:00:00")
    state = {"gun": "2026-11-30", "modeller": {"gemini-3-flash-preview": stat(ok=12, last="ok")}}
    run = {"modeller": {"gemini-3-flash-preview": stat(ok=8, full=True, last="full"),
                        "gemini-flash-latest": stat(busy=2, last="busy")}, "on_kontrol": []}
    merged = kota.merge(state, run, "2026-11-30", now)
    assert merged["modeller"]["gemini-3-flash-preview"] == stat(ok=20, full=True, last="full")
    assert merged["modeller"]["gemini-flash-latest"] == stat(busy=2, last="busy")
    assert merged["guncelleme"] == now.isoformat()


def test_merge_resets_counts_on_a_new_day_but_cursor_stays_full_until_it_answers():
    old = {"gun": "2026-11-30", "modeller": {"gemini-3-flash-preview": stat(ok=20, full=True, last="full"),
                                            "cursor": stat(full=True, last="full")}}
    merged = kota.merge(old, None, "2026-12-01", utc("2026-12-01T09:00:00"))
    assert merged["gun"] == "2026-12-01"
    assert "gemini-3-flash-preview" not in merged["modeller"]
    assert merged["modeller"]["cursor"]["full"] is True  # aylık plan: gün değişince boşalmaz
    answered = kota.merge(merged, {"modeller": {"cursor": stat(ok=1, last="ok")}}, "2026-12-01",
                          utc("2026-12-01T10:00:00"))
    assert answered["modeller"]["cursor"]["full"] is False


def test_merge_keeps_update_time_when_nothing_changed():
    now = utc("2026-11-30T12:00:00")
    state = kota.merge({}, {"modeller": {"gemini-flash-latest": stat(ok=1, last="ok")}}, "2026-11-30", now)
    again = kota.merge(state, {"modeller": {}}, "2026-11-30", utc("2026-11-30T13:00:00"))
    assert again == state


def test_table_shows_used_bar_percent_and_state_per_model():
    state = {"gun": "2026-11-30", "guncelleme": "2026-11-30T14:20:00+00:00", "on_kontrol": [], "modeller": {
        "gemini-flash-latest": stat(busy=6, last="busy"),
        "gemini-3-flash-preview": stat(ok=17, full=True, last="full"),
        "cursor": stat(full=True, last="full"),
        "gemini-3.6-flash": stat(ok=5, last="ok"),
    }}
    table = kota.render(state)
    lines = {line.split()[0]: line for line in table.splitlines() if line.startswith(("gemini", "Cursor"))}
    assert "20 / 20" in lines["gemini-3-flash-preview"] and "█" * 20 in lines["gemini-3-flash-preview"]
    assert "%100" in lines["gemini-3-flash-preview"] and lines["gemini-3-flash-preview"].endswith("DOLDU")
    assert "0 / 20" in lines["gemini-flash-latest"] and "░" * 20 in lines["gemini-flash-latest"]
    assert lines["gemini-flash-latest"].endswith("kullanılamıyor (503)")
    assert "5 / 20" in lines["gemini-3.6-flash"] and "█" * 5 + "░" * 15 in lines["gemini-3.6-flash"]
    assert "%25" in lines["gemini-3.6-flash"] and lines["gemini-3.6-flash"].endswith("çalışıyor")
    assert lines["Cursor"].endswith("DOLDU") and "█" * 20 in lines["Cursor"]
    assert "01.12 09:00" in table and "30.11 15:20" in table  # sıfırlanma ve güncelleme, Berlin saati
    order = [name for name in lines]
    assert order == ["gemini-3.8-flash", "gemini-3-flash-preview", "Cursor", "gemini-3.6-flash",
                     "gemini-flash-latest"]  # önce sabit sıra; diğer modeller kullanılınca sona eklenir
    # Sütunlar hizalı: oran çubukları aynı yerde başlar.
    starts = {line.index("█") if "█" in line else line.index("░") for line in lines.values()}
    assert len(starts) == 1


def test_table_shows_unused_models_and_precheck_findings():
    state = {"gun": "2026-12-01", "modeller": {}, "on_kontrol": [
        {"gorev": "G-090", "sorunlar": ["`api.js` listede yok."]}]}
    table = kota.render(state)
    assert "gemini-3.8-flash" in table and "kullanılmadı" in table
    assert "G-090" in table and "`api.js` listede yok." in table
    assert "G-0" not in kota.render({"gun": "2026-12-01", "modeller": {}, "on_kontrol": []})


def test_main_writes_state_and_table_and_appends_summary(tmp_path):
    durum, kullanim, tablo, ozet = (tmp_path / n for n in ("kota.json", "kullanim.json", "KOTA.md", "ozet.md"))
    kullanim.write_text(json.dumps({"modeller": {"gemini-flash-latest": stat(ok=3, last="ok")}, "on_kontrol": []}),
                        encoding="utf-8")
    args = ["--durum", str(durum), "--kullanim", str(kullanim), "--tablo", str(tablo), "--ozet", str(ozet),
            "--simdi", "2026-11-30T12:00:00+00:00"]
    assert kota.main(args) == 0
    assert json.loads(durum.read_text(encoding="utf-8"))["modeller"]["gemini-flash-latest"]["ok"] == 3
    assert "3 / 20" in tablo.read_text(encoding="utf-8") and "3 / 20" in ozet.read_text(encoding="utf-8")
    kullanim.unlink()  # çalışmadan (ör. kota işareti) gelen güncelleme: dosya yok, tablo yine yazılır
    assert kota.main(args[:2] + ["--kullanim", str(kullanim), "--tablo", str(tablo),
                                 "--simdi", "2026-12-01T09:30:00+00:00"]) == 0
    assert "0 / 20" in tablo.read_text(encoding="utf-8")  # yeni gün: sıfırlandı


def test_table_shows_mistral_openrouter_and_paid_gemini():
    state = {"gun": "2026-12-01", "on_kontrol": [], "modeller": {
        "mistral": stat(ok=7, last="ok"),
        "openrouter": stat(ok=12, last="ok"),
        "gemini-3.8-flash (ücretli)": stat(ok=3, last="ok"),
    }}
    table = kota.render(state)
    mistral = next(line for line in table.splitlines() if line.startswith("Mistral"))
    assert "7 istek" in mistral and mistral.endswith("çalışıyor")  # aylık hak: günlük sınır yok
    router = next(line for line in table.splitlines() if line.startswith("OpenRouter"))
    assert "12 / 50" in router and "%24" in router  # ücretsiz: günde 50 istek
    paid = next(line for line in table.splitlines() if line.startswith("Gemini 3.8 (ücretli)"))
    assert "3 istek" in paid


def test_paid_gemini_stays_full_until_credit_is_added():
    old = {"gun": "2026-11-30", "modeller": {"gemini-3.8-flash (ücretli)": stat(full=True, last="full")}}
    merged = kota.merge(old, None, "2026-12-01", utc("2026-12-01T09:00:00"))
    assert merged["modeller"]["gemini-3.8-flash (ücretli)"]["full"] is True
