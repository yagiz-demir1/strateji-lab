"""G-107: Streamlit arayüzü kaldırıldı; kod ve paket listesi Streamlit'e (ve onun grafik paketi plotly'ye) bağlı değil."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REMOVED = {"streamlit", "plotly"}


def imported_packages(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module.split(".")[0])
    return names


def test_no_source_or_test_file_imports_streamlit_or_plotly():
    offenders = {}
    for folder in ("src", "tests", "araclar"):
        for path in (ROOT / folder).rglob("*.py"):
            found = imported_packages(path) & REMOVED
            if found:
                offenders[path.relative_to(ROOT).as_posix()] = sorted(found)
    assert offenders == {}


def test_requirements_do_not_list_streamlit_or_plotly():
    for name in ("requirements.txt", "requirements-test.txt"):
        lines = [line.split("#")[0].strip().lower() for line in (ROOT / name).read_text(encoding="utf-8").splitlines()]
        assert not [line for line in lines if line.startswith(tuple(REMOVED))], name


def test_streamlit_screen_files_are_gone_but_shared_logic_stays():
    ui = ROOT / "src" / "stratlab" / "ui"
    for gone in ("app.py", "pages", "charts.py", "tv_chart.py", "layers.py", "options.py"):  # options: G-109
        assert not (ui / gone).exists(), gone
    # Web uygulamasının, toplu çalıştırmanın ve deney motorunun kullandığı ortak modüller yerinde.
    for kept in ("logic.py", "params.py", "compare.py", "workshop.py", "watchlists.py",
                 "drawings.py", "saved_strategies.py"):
        assert (ui / kept).is_file(), kept
