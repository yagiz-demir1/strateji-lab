"""Ajanın kota tablosu: her ajan çalışmasından sonra `kayit/kota` dalındaki KOTA.md güncellenir (30.11).

Gemini'nin ücretsiz katmanında her modelin günde ~20 isteği var (KARARLAR.md, ölçüldü); kota Pasifik saatiyle
gece yarısı (Berlin'de 09:00) sıfırlanır. Google kalan kotayı API'de göstermediği için sayılar ajanın kendi
kayıtlarından toplanır (`.ajan/kullanim.json`, ajan.py yazar): elle yapılan denemeler görünmez. Bir modelin
kotasının dolduğu Google'ın "günlük kota doldu" cevabıyla kesinleşir; o satır %100 olur.

Sadece standart kütüphane: iş akışında kurulum yapılmayan çalışmalarda da çalışır.

Kullanım:
    python3 kota.py --durum kota.json --kullanim .ajan/kullanim.json --tablo KOTA.md [--ozet "$GITHUB_STEP_SUMMARY"]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")
BERLIN = ZoneInfo("Europe/Berlin")
# Ajanın deneme sırası (ajan.py: ücretsiz Gemini → Cursor → son Gemini → Mistral → OpenRouter → ücretli Gemini);
# tabloda bu sırayla görünür. Diğer modeller (zincirin geri kalanı) kullanılınca sona eklenir.
PAID = "gemini-3.8-flash (ücretli)"
MODELS = ("gemini-3.8-flash", "gemini-3-flash-preview", "cursor", "gemini-3.6-flash", "mistral", "openrouter", PAID)
LABELS = {"cursor": "Cursor (ücretsiz plan)", "openrouter": "OpenRouter (ücretsiz)", "mistral": "Mistral (ücretsiz)",
          PAID: "Gemini 3.8 (ücretli)"}
DEFAULT_DAILY_LIMIT = 20  # Gemini Flash ücretsiz katmanı, model başına (KARARLAR.md)
# Günlük sınırı olmayanlar (None): Cursor (aylık plan), Mistral (aylık token hakkı), ücretli Gemini (ön ödemeli kredi).
DAILY_LIMITS = {"openrouter": 50, "cursor": None, "mistral": None}
PERSISTENT = {"cursor", "mistral"}  # doluluğu gün değişince silinmez; bir cevap gelince silinir
BAR_WIDTH = 20
NAME_WIDTH = 26


def empty_stat() -> dict:
    return {"ok": 0, "busy": 0, "full": False, "last": ""}


def quota_day(now: datetime) -> str:
    """Kota günü (Pasifik tarihi): Berlin'de 09:00'da (kışın ve yazın) değişir."""
    return now.astimezone(PACIFIC).date().isoformat()


def reset_time(day: str) -> datetime:
    """Bu kota gününün bittiği an, Berlin saatiyle."""
    midnight = datetime.combine(date.fromisoformat(day) + timedelta(days=1), time(0), tzinfo=PACIFIC)
    return midnight.astimezone(BERLIN)


def merge(state: dict, run: dict | None, day: str, now: datetime) -> dict:
    """Eski durumla bir çalışmanın kullanımını birleştirir. Gün değiştiyse sayılar sıfırlanır.
    Güncelleme zamanı sadece içerik değişince yenilenir (değişmeyen tablo yeniden kaydedilmez)."""
    old_models = state.get("modeller", {})
    if state.get("gun") == day:
        models = {name: dict(stat) for name, stat in old_models.items()}
    else:
        models = {name: {**empty_stat(), "full": True, "last": "full"} for name, stat in old_models.items()
                  if (name in PERSISTENT or name.endswith("(ücretli)")) and stat.get("full")}
    findings = state.get("on_kontrol", [])
    if run:
        for name, stat in run.get("modeller", {}).items():
            current = models.setdefault(name, empty_stat())
            current["ok"] += int(stat.get("ok", 0))
            current["busy"] += int(stat.get("busy", 0))
            current["full"] = bool(current["full"] or stat.get("full"))
            if stat.get("last"):
                current["last"] = stat["last"]
            if stat.get("last") == "ok":
                current["full"] = False  # cevap geldiyse kota dolu değil
        if "on_kontrol" in run:
            findings = run["on_kontrol"]
    merged = {"gun": day, "modeller": models, "on_kontrol": findings}
    unchanged = {key: state.get(key) for key in merged} == merged
    merged["guncelleme"] = state.get("guncelleme") if unchanged and state.get("guncelleme") else now.isoformat()
    return merged


def _row(name: str, stat: dict) -> str:
    label = LABELS.get(name, name)
    limit = None if name.endswith("(ücretli)") else DAILY_LIMITS.get(name, DEFAULT_DAILY_LIMIT)
    full = stat["full"]
    if limit is None:
        used_text = f"{stat['ok']} istek" if stat["ok"] else "—"
        fraction, percent = (1.0, "%100") if full else (0.0, "—")
    else:
        used = limit if full else stat["ok"]
        fraction = min(1.0, used / limit)
        used_text, percent = f"{used} / {limit}", f"%{round(fraction * 100)}"
    filled = round(fraction * BAR_WIDTH)
    bar = "█" * filled + "░" * (BAR_WIDTH - filled)
    if full:
        state = "DOLDU"
    elif stat["last"] == "busy":
        state = "kullanılamıyor (503)"
    elif stat["ok"]:
        state = "çalışıyor"
    else:
        state = "kullanılmadı"
    return f"{label:<{NAME_WIDTH}}{used_text:>10}   {bar} {percent:>4}    {state}"


def render(state: dict) -> str:
    models = state.get("modeller", {})
    names = list(MODELS) + [name for name in models if name not in MODELS]
    reset = reset_time(state["gun"]).strftime("%d.%m %H:%M")
    lines = ["# Ajan kotaları", ""]
    info = f"Sıfırlanma: {reset} (Berlin)"
    if state.get("guncelleme"):
        updated = datetime.fromisoformat(state["guncelleme"]).astimezone(BERLIN).strftime("%d.%m %H:%M")
        info += f" · Son güncelleme: {updated}"
    lines += [info, "", "```",
              f"{'Model':<{NAME_WIDTH}}{'Kullanılan':>10}   {'Oran':<{BAR_WIDTH}} {'':>4}    Durum"]
    lines += [_row(name, models.get(name, empty_stat())) for name in names]
    lines.append("```")
    findings = state.get("on_kontrol") or []
    if findings:
        lines += ["", "Ön kontrolde bekleyen görevler (görev metni düzeltilmeli; ajan bunlara istek harcamaz):"]
        lines += [f"- {item['gorev']}: {' '.join(item['sorunlar'])}" for item in findings]
    return "\n".join(lines) + "\n"


def _read_json(path: Path | None) -> dict | None:
    if path is None or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ajanın kota tablosunu günceller.")
    parser.add_argument("--durum", type=Path, required=True, help="biriken durum (kayit/kota dalında kota.json)")
    parser.add_argument("--kullanim", type=Path, help="bu çalışmanın kullanımı (.ajan/kullanim.json)")
    parser.add_argument("--tablo", type=Path, required=True, help="yazılacak tablo (KOTA.md)")
    parser.add_argument("--ozet", type=Path, help="tablonun ekleneceği çalışma özeti ($GITHUB_STEP_SUMMARY)")
    parser.add_argument("--simdi", help="şimdiki zaman (test için, ISO biçiminde)")
    args = parser.parse_args(argv)
    now = datetime.fromisoformat(args.simdi) if args.simdi else datetime.now(timezone.utc)
    state = _read_json(args.durum) or {}
    merged = merge(state, _read_json(args.kullanim), quota_day(now), now)
    table = render(merged)
    if merged != state or not args.tablo.is_file():
        args.durum.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        args.tablo.write_text(table, encoding="utf-8")
    if args.ozet:
        with args.ozet.open("a", encoding="utf-8") as handle:
            handle.write("\n" + table)
    print(table)
    return 0


if __name__ == "__main__":
    sys.exit(main())
