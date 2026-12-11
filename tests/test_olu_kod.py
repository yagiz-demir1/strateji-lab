"""Ölü kod bekçisi (G-180): programın hiçbir yerinden kullanılmayan modül ve fonksiyon kalmasın.

"Kullanılıyor" = adı `src/`, `araclar/`, `.github/` (iş akışları, ajan betikleri), `README.md` ya da `*.bat` içinde
geçiyor. Sadece testlerin çağırdığı kod ölü sayılır: uygulamaya bir şey katmaz, bakım yükü ve yanlış ipucu olur.

- Modül: başlangıç noktalarından (`vela.web`, `vela.run`, iş akışlarının `python -m` ile çalıştırdığı modüller…)
  içe aktarmayla ulaşılamayan her `src/vela` modülü hatadır.
- Fonksiyon/sınıf: modülün en üst düzeyinde tanımlı, süsleyicisiz (`@app.get` gibi kayıtlar hariç) ve adı
  `src/` kodunda (çağrı, öznitelik, içe aktarma, `getattr` metni) ya da yukarıdaki dosyalarda hiç geçmeyen her ad
  hatadır. Başka bir şeyin aynı adı taşıması kullanılıyor sayılır (kaba ama yanlış alarm vermez).

Gerçekten gerekli bir istisna varsa `IZINLI`'ye nedeniyle eklenir.
"""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

# Modül adı ya da "modül:ad" → neden. Boş kalması hedeflenir.
IZINLI = {
    # Nedensellik motoru başka bir çalışmada geliştiriliyor; bağlanınca kullanılacak.
    "vela.causal.step:run_step": "nedensellik adım adım çalıştırıcı (geliştiriliyor)",
    "vela.causal.sharp:known_causes": "nedensellik bilinen nedenler (geliştiriliyor)",
    # Gece veri hazırlığı: iş akışı gizli vela-veri deposunda (python -m vela.data.nightly).
    "vela.data.nightly": "gece veri hazırlığı (iş akışı vela-veri'de)",
    "vela.data.eodhd": "gece veri EODHD kaynağı ve karşılaştırma aracı (iş akışları vela-veri'de, G-202)",
    # Hizalı tablo (nedensellik altyapısı): doldurulmuş kapanış, nedensellik testleri bağlanınca kullanılacak.
    "vela.data.panel:asof_close": "hizalı tablo yardımcısı (nedensellik altyapısı)",
    # Komut satırı aracı: README ve testler belgeliyor (python -m vela.experiments.run).
    "vela.experiments.run": "deney komut satırı aracı",
}


def _modules() -> dict[str, Path]:
    mods = {}
    for path in SRC.rglob("*.py"):
        name = ".".join(path.relative_to(SRC).with_suffix("").parts)
        mods[name.removesuffix(".__init__")] = path
    return mods


def _imports(name: str, path: Path, mods: dict[str, Path]) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    package = name if path.name == "__init__.py" else name.rsplit(".", 1)[0]
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = package.split(".")[: len(package.split(".")) - (node.level - 1)]
                base = ".".join(parts + ([base] if base else []))
            found.add(base)
            found.update(f"{base}.{alias.name}" for alias in node.names)
    found.update(re.findall(r"[\"'](vela\.[\w.]+)[\"']", path.read_text(encoding="utf-8")))
    result = set()
    for item in found:
        while item:
            if item in mods:
                result.add(item)
            item = item.rsplit(".", 1)[0] if "." in item else ""
    return result


def _outside_texts() -> list[str]:
    paths = [ROOT / "README.md", *ROOT.glob("*.bat"), *(ROOT / "araclar").rglob("*.*"), *(ROOT / ".github").rglob("*.*")]
    texts = []
    for path in paths:
        if path.is_file() and path.suffix in {".md", ".bat", ".py", ".ps1", ".sh", ".yml", ".yaml", ".txt"}:
            texts.append(path.read_text(encoding="utf-8", errors="replace"))
    return texts


def test_every_module_is_reachable_from_an_entry_point():
    mods = _modules()
    outside = "\n".join(_outside_texts())
    entries = {name for name in mods if re.search(rf"\b{re.escape(name)}\b", outside)}
    entries |= {"vela", "stratlab", "stratlab.web", "vela.web.masaustu"}  # paket kökleri ve exe giriş dosyası
    seen, stack = set(), [name for name in entries if name in mods]
    while stack:
        name = stack.pop()
        if name not in seen:
            seen.add(name)
            stack.extend(_imports(name, mods[name], mods))
    dead = sorted(name for name in set(mods) - seen if name not in IZINLI and not name.endswith("__main__"))
    assert dead == [], f"Hiçbir giriş noktasından ulaşılamayan modüller: {dead}"


def _used_names(tree: ast.AST) -> list[str]:
    """Koddaki ad kullanımları (çağrı, öznitelik, içe aktarma); metin içindeki geçişler sayılmaz."""
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.append(node.id)
        elif isinstance(node, ast.Attribute):
            names.append(node.attr)
        elif isinstance(node, ast.alias):
            names.append(node.name.rsplit(".", 1)[-1])
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.isidentifier():
            names.append(node.value)  # getattr(modül, "ad") ve __all__
    return names


def test_every_top_level_function_and_class_is_used():
    mods = _modules()
    trees = {name: ast.parse(path.read_text(encoding="utf-8")) for name, path in mods.items()}
    used = {}
    for tree in trees.values():
        for word in _used_names(tree):
            used[word] = used.get(word, 0) + 1
    outside = "\n".join(_outside_texts())
    dead = []
    for name, tree in sorted(trees.items()):
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) or node.decorator_list:
                continue
            if used.get(node.name) or re.search(rf"\b{re.escape(node.name)}\b", outside):
                continue
            if f"{name}:{node.name}" not in IZINLI:
                dead.append(f"{name}:{node.name}")
    assert dead == [], f"Sadece testlerin kullandığı (ya da hiç kullanılmayan) fonksiyon/sınıflar: {dead}"


def test_allowlist_has_no_stale_entries():
    mods = _modules()
    for key in IZINLI:
        module, _, attr = key.partition(":")
        assert module in mods, f"IZINLI'deki modül artık yok: {key}"
        if attr:
            assert re.search(rf"^(def|class) {attr}\b", mods[module].read_text(encoding="utf-8"), re.M), \
                f"IZINLI'deki ad artık yok: {key}"
