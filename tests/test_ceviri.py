"""G-160: İngilizce çeviri sözlüğü (`static/i18n/en.json`).

Arayüz metinleri kodda Türkçe kalır; English seçilince `js/i18n.js` sayfadaki yazıları bu sözlükle değiştirir.
Burada: index.html'deki her görünen metnin ve ipucunun sözlükte karşılığı var mı, sözlük düzgün mü.
"""

import json
import re
from html.parser import HTMLParser

from vela.web.app import STATIC_DIR

DICTIONARY = STATIC_DIR / "i18n" / "en.json"
ATTRIBUTES = {"title", "placeholder", "aria-label", "alt", "label"}
SKIP_TAGS = {"script", "style", "textarea", "code", "kbd", "samp"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
TURKISH_LETTERS = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
LETTER = re.compile(r"[^\W\d_]")


def normalize(text: str) -> str:
    return " ".join(text.split())


class _Texts(HTMLParser):
    """index.html'deki çevrilecek metinler: `translate="no"` ve kod öğelerinin içi hariç."""

    def __init__(self):
        super().__init__()
        self.stack: list[bool] = []  # her açık öğe için: içi atlanıyor mu
        self.texts: list[str] = []

    def skipping(self) -> bool:
        return bool(self.stack) and self.stack[-1]

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        skip = self.skipping() or tag in SKIP_TAGS or values.get("translate") == "no"
        if not skip:
            for name, value in attrs:
                if name in ATTRIBUTES and value and LETTER.search(value):
                    self.texts.append(normalize(value))
        if tag not in VOID_TAGS:
            self.stack.append(skip)

    def handle_endtag(self, tag):
        if tag not in VOID_TAGS and self.stack:
            self.stack.pop()

    def handle_data(self, data):
        text = normalize(data)
        if text and not self.skipping() and LETTER.search(text):
            self.texts.append(text)


def load_dictionary() -> dict:
    def no_duplicates(pairs):
        keys = [key for key, _ in pairs]
        duplicates = {key for key in keys if keys.count(key) > 1}
        assert not duplicates, f"aynı anahtar iki kez: {sorted(duplicates)}"
        return dict(pairs)

    return json.loads(DICTIONARY.read_text(encoding="utf-8"), object_pairs_hook=no_duplicates)


def index_texts() -> list[str]:
    parser = _Texts()
    parser.feed((STATIC_DIR / "index.html").read_text(encoding="utf-8"))
    return parser.texts


def test_dictionary_is_valid_json_without_duplicate_keys():
    dictionary = load_dictionary()
    assert set(dictionary) <= {"exact", "patterns", "scoped"}
    assert len(dictionary["exact"]) > 500


def test_every_text_in_index_html_has_an_english_translation():
    exact = {normalize(key) for key in load_dictionary()["exact"]}
    missing = sorted({text for text in index_texts() if text not in exact})
    assert missing == []


def test_translations_contain_no_turkish_letters():
    dictionary = load_dictionary()
    values = list(dictionary["exact"].values()) + list(dictionary["patterns"].values())
    values += [english for entries in dictionary["scoped"].values() for english in entries.values()]
    # Türkçe özel adlar (anahtar dosyası, değişken adları, KAP) çeviride kalabilir; harf denetiminden önce çıkarılır.
    allowed = ("anahtarlar.env", "GEMINI_UCRETLI_API_KEY", "VELA_VERI_ANAHTARI", "baslat.ps1")
    leftovers = []
    for value in values:
        for name in allowed:
            value = value.replace(name, "")
        if TURKISH_LETTERS.search(value):
            leftovers.append(value)
    assert leftovers == []


def test_pattern_placeholders_match():
    for turkish, english in load_dictionary()["patterns"].items():
        count = turkish.count("{}") + turkish.count("{n}")  # {n}: sayıyla başlayan parça
        assert count > 0, turkish
        used = sorted({int(n) for n in re.findall(r"\{(\d+)\}", english)})
        assert used == list(range(1, count + 1)), (turkish, english)


def test_language_names_are_not_translated():
    # Dil menüsü ve satırdaki değer her dilde kendi adıyla görünür (Türkçe / English).
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    assert '<select id="ayarlar-dil" translate="no">' in html
    assert 'id="ayarlar-deger-dil" translate="no"' in html


def test_default_language_is_one_setting_shared_with_index_html():
    # Varsayılan dil tek yerde (i18n.js DEFAULT_LANGUAGE); index.html'deki ilk betik aynı değeri kullanır.
    script = (STATIC_DIR / "js" / "i18n.js").read_text(encoding="utf-8")
    default = re.search(r"export const DEFAULT_LANGUAGE = '(\w+)';", script).group(1)
    assert default == "tr"
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    assert f"(localStorage.getItem('vela.dil') || '{default}') === 'en'" in html
