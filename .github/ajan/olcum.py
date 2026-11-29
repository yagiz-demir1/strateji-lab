"""Haftalık ölçüm: ajanın son 7 gündeki önerilerini sayar ve OLCUM.md'ye bir satır ekler.

Çalıştırma (GitHub CLI ile, sadece okur):
    python .github/ajan/olcum.py --repo sahip/depo --yaz OLCUM.md

Sınıflandırma (öneri dalı `ajan/` ile başlar):
- Değiştirmeden birleşen: birleşti ve ajanın commit'i dışında sadece main'den birleştirme commit'i var.
- Düzeltmeyle birleşen: birleşti ve ajan dışında birinin (Claude/insan) kod ya da test değiştiren commit'i var
  (sadece ILERLEME/KARARLAR/BACKLOG gibi not dosyalarına dokunan commit'ler sayılmaz).
  Küçük/büyük ayrımı otomatik yapılamaz; ≤10 satırlık düzeltmeler ayrıca sayılır (yaklaşık ölçü).
- Reddedilen: birleşmeden kapatıldı.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

AGENT_LOGIN = "github-actions[bot]"
AGENT_BRANCH = "ajan/"
REQUESTS_RE = re.compile(r"(\d+) istek")
MODEL_RE = re.compile(r"- Model: ([^;\n]+);")
# Sadece bu dosyalara dokunan commit düzeltme sayılmaz (çakışma çözümü, ilerleme notu).
SMALL_FIX_LINES = 10  # "küçük düzeltme" için yaklaşık ölçü (asıl tanım: 5 dakikadan kısa, mantığı değiştirmeyen)
BOOKKEEPING = {"ILERLEME.md", "KARARLAR.md", "BACKLOG.md", "OLCUM.md", "YOL_HARITASI.md"}


@dataclass
class PullStats:
    number: int
    state: str  # "degismeden" | "duzeltmeli" | "reddedildi" | "acik"
    fix_lines: int = 0
    requests: int | None = None
    model: str = ""
    hours_to_merge: float | None = None


@dataclass
class WeekStats:
    pulls: list[PullStats] = field(default_factory=list)
    runs_ok: int = 0
    runs_failed: int = 0

    def count(self, state: str) -> int:
        return sum(p.state == state for p in self.pulls)


def parse_time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def is_agent_commit(commit: dict) -> bool:
    login = (commit.get("author") or {}).get("login", "")
    return login == AGENT_LOGIN or commit.get("commit", {}).get("author", {}).get("name") == AGENT_LOGIN


def is_merge_commit(commit: dict) -> bool:
    return len(commit.get("parents", [])) > 1


def classify(pull: dict, commits: list[dict], fix_lines: int = 0) -> PullStats:
    """Bir öneriyi commit'lerine göre sınıflandırır (saf fonksiyon)."""
    body = pull.get("body") or ""
    requests = REQUESTS_RE.search(body)
    model = MODEL_RE.search(body)
    created, merged = parse_time(pull.get("created_at")), parse_time(pull.get("merged_at"))
    if merged:
        fixed = fix_lines > 0 and any(not is_agent_commit(c) and not is_merge_commit(c) for c in commits)
        state = "duzeltmeli" if fixed else "degismeden"
    elif pull.get("state") == "closed":
        state = "reddedildi"
    else:
        state = "acik"
    return PullStats(
        number=int(pull["number"]),
        state=state,
        fix_lines=fix_lines if state == "duzeltmeli" else 0,
        requests=int(requests.group(1)) if requests else None,
        model=model.group(1).strip() if model else "",
        hours_to_merge=(merged - created).total_seconds() / 3600 if merged and created else None,
    )


def week_span(start: datetime, end: datetime) -> str:
    if (start.month, start.year) == (end.month, end.year):
        return f"{start:%d}–{end:%d.%m.%Y}"
    return f"{start:%d.%m}–{end:%d.%m.%Y}"


def table_row(label: str, stats: WeekStats) -> str:
    opened = len(stats.pulls)
    notes = []
    fixed = [p for p in stats.pulls if p.state == "duzeltmeli"]
    small = sum(p.fix_lines <= SMALL_FIX_LINES for p in fixed)
    if fixed:
        lines = [p.fix_lines for p in fixed]
        medium = sum(SMALL_FIX_LINES < n <= 50 for n in lines)
        notes.append(f"düzeltilen satır: ≤{SMALL_FIX_LINES} satır {small}, {SMALL_FIX_LINES + 1}–50 satır {medium}, "
                     f">50 satır {len(lines) - small - medium} (medyan {statistics.median(lines):g}, "
                     f"en çok {max(lines)} #{max(fixed, key=lambda p: p.fix_lines).number})")
    if stats.count("acik"):
        notes.append(f"{stats.count('acik')} öneri hâlâ açık")
    requests = [p.requests for p in stats.pulls if p.requests is not None]
    if requests:
        notes.append(f"öneri başına istek medyanı {statistics.median(requests):g}")
    models: dict[str, int] = {}  # bir öneride birden çok model kullanıldıysa her biri sayılır
    for p in stats.pulls:
        for name in filter(None, (m.strip() for m in p.model.split(","))):
            models[name] = models.get(name, 0) + 1
    if models:
        notes.append("modeller: " + ", ".join(f"{m} {n}" for m, n in sorted(models.items(), key=lambda kv: -kv[1])))
    hours = [p.hours_to_merge for p in stats.pulls if p.hours_to_merge is not None]
    if hours:
        notes.append(f"birleşme süresi medyanı {statistics.median(hours):.1f} saat")
    total_runs = stats.runs_ok + stats.runs_failed
    if total_runs:
        notes.append(f"ajan çalışması: {total_runs} (başarılı {stats.runs_ok}, başarısız {stats.runs_failed})")
    note = "Otomatik ölçüm. " + "; ".join(notes) + "." if notes else "Otomatik ölçüm."
    cells = [label, opened, opened, stats.count("degismeden"), f"{len(fixed)} (≤{SMALL_FIX_LINES} satır: {small})",
             stats.count("reddedildi"), note]
    return "| " + " | ".join(str(c) for c in cells) + " |"


def data_rows(text: str) -> list[str]:
    lines = text.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.startswith("| Hafta"))
    except StopIteration:
        return []
    rows = []
    for line in lines[start + 2:]:
        if not line.startswith("|"):
            break
        rows.append(line)
    return rows


def row_span(row: str) -> str:
    return row.split("|")[1].strip().split(" (")[0]


def insert_row(text: str, row: str) -> tuple[str, bool]:
    """Satırı tablonun sonuna ekler. Aynı haftanın otomatik satırı varsa yerine yazar; elle yazılmış
    (inceleme notlu) satır varsa dokunmaz. Dönüş: (yeni metin, değişti mi)."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("| Hafta"))
    end = start + 2
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    for i in range(start + 2, end):
        if row_span(lines[i]) == row_span(row):
            if "Otomatik ölçüm" not in lines[i]:
                return text, False
            lines[i] = row
            return "\n".join(lines) + "\n", True
    lines.insert(end, row)
    return "\n".join(lines) + "\n", True


# --- GitHub'dan okuma (sadece REST, sadece okuma) ---------------------------


def gh_json(path: str, attempts: int = 3) -> list | dict:
    for attempt in range(1, attempts + 1):
        proc = subprocess.run(["gh", "api", "--paginate", "--slurp", path], capture_output=True, text=True)
        if proc.returncode == 0:
            break
        if attempt == attempts:
            raise RuntimeError(f"gh api {path} başarısız: {proc.stderr.strip()[:300]}")
        time.sleep(5 * attempt)  # geçici ağ hatası ya da hız sınırı
    pages = json.loads(proc.stdout)
    if pages and isinstance(pages[0], list):
        return [item for page in pages for item in page]
    return pages[0] if len(pages) == 1 else pages


def collect(repo: str, since: datetime, until: datetime) -> WeekStats:
    stats = WeekStats()
    pulls = gh_json(f"repos/{repo}/pulls?state=all&sort=created&direction=desc&per_page=100")
    for pull in pulls:
        created = parse_time(pull["created_at"])
        if not pull["head"]["ref"].startswith(AGENT_BRANCH) or not (since <= created < until):
            continue
        commits = gh_json(f"repos/{repo}/pulls/{pull['number']}/commits?per_page=100")
        fix_lines = 0
        for commit in commits:
            if not is_agent_commit(commit) and not is_merge_commit(commit):
                detail = gh_json(f"repos/{repo}/commits/{commit['sha']}")
                fix_lines += sum(int(f.get("changes", 0)) for f in detail.get("files", [])
                                 if f.get("filename") not in BOOKKEEPING)
        stats.pulls.append(classify(pull, commits, fix_lines))
    runs = gh_json(f"repos/{repo}/actions/workflows/ajan.yml/runs?per_page=100&created=>={since:%Y-%m-%d}")
    for page in runs if isinstance(runs, list) else [runs]:
        for run in page.get("workflow_runs", []):
            created = parse_time(run["created_at"])
            if since <= created < until and run.get("status") == "completed":
                if run.get("conclusion") == "success":
                    stats.runs_ok += 1
                elif run.get("conclusion") == "failure":
                    stats.runs_failed += 1
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--gun", type=int, default=7, help="kaç günlük pencere (varsayılan 7)")
    parser.add_argument("--yaz", help="satırın ekleneceği OLCUM.md yolu")
    args = parser.parse_args(argv)
    if not args.repo:
        print("--repo gerekli.", file=sys.stderr)
        return 1
    until = datetime.now(timezone.utc)
    since = until - timedelta(days=args.gun)
    stats = collect(args.repo, since, until)
    path = Path(args.yaz) if args.yaz else None
    text = path.read_text(encoding="utf-8") if path and path.is_file() else ""
    span = week_span(since + timedelta(days=1), until)
    rows = data_rows(text)
    same = [r for r in rows if row_span(r) == span]
    label = same[0].split("|")[1].strip() if same else f"{span} ({len(rows) + 1}. hafta)"
    row = table_row(label, stats)
    print(row)
    if path:
        new_text, changed = insert_row(text, row)
        if changed:
            path.write_text(new_text, encoding="utf-8")
        else:
            print("Bu haftanın elle yazılmış satırı var; OLCUM.md değiştirilmedi.")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(f"## Haftalık ölçüm\n\n{row}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
