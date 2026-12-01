"""GitHub iş akışları (.github/workflows) için ortak kurallar."""

import re
from pathlib import Path

import pytest

WORKFLOWS = sorted((Path(__file__).resolve().parents[1] / ".github" / "workflows").glob("*.yml"))
REPO_GUARD = "github.repository == 'yagiz-demir1/strateji-lab'"


def job_conditions(text: str) -> dict:
    """İş adı → işin `if:` koşulu (çok satırlıysa tek satıra birleştirilmiş; yoksa None)."""
    lines = text.splitlines()
    jobs: dict = {}
    current = None
    i = lines.index("jobs:") + 1
    while i < len(lines):
        line = lines[i]
        header = re.match(r"^  ([A-Za-z0-9_-]+):\s*(#.*)?$", line)
        if header:
            current = header.group(1)
            jobs[current] = None
        elif current and line.startswith("    if:"):
            expression = line.split("if:", 1)[1].strip()
            if expression in (">-", ">", "|-", "|"):
                parts = []
                while i + 1 < len(lines) and (lines[i + 1].startswith("      ") or not lines[i + 1].strip()):
                    i += 1
                    parts.append(lines[i].strip())
                expression = " ".join(part for part in parts if part)
            jobs[current] = expression
        elif line and not line.startswith(" ") and not line.startswith("#"):
            break
        i += 1
    return jobs


def test_workflow_files_are_found():
    assert len(WORKFLOWS) >= 10


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_every_job_runs_only_in_the_main_repository(workflow):
    """Yedek deposu (strateji-lab-yedek) projenin birebir kopyası; iş akışlarını orada da çalıştırırsa zamanlanmış
    işler (ileri günlük, arşiv …) kendi kayıtlarını yazar ve yedek kopyalama reddedilir (01.12'de oldu)."""
    jobs = job_conditions(workflow.read_text(encoding="utf-8"))
    assert jobs, workflow.name
    for name, condition in jobs.items():
        assert condition and condition.startswith(REPO_GUARD), f"{workflow.name}: {name} -> {condition!r}"


def test_condition_reader_joins_multi_line_conditions():
    text = "on: push\njobs:\n  a:\n    if: >-\n      x == 1 &&\n      y == 2\n    runs-on: ubuntu-latest\n  b:\n    runs-on: ubuntu-latest\n"
    assert job_conditions(text) == {"a": "x == 1 && y == 2", "b": None}
