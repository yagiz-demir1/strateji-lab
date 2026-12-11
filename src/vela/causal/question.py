"""Türkçe soruyu tek bir nedensellik zincirine çevirme (G-153, Yağız 10.12, yapay zeka 1. paket).

Kullanıcı "Petrol düşerse THYAO ne olur?" gibi bir soru yazar; Gemini bunu motorun zincir tarifine çevirir ve
zincir kurucu doldurulur. Çeviri **ölçüm değildir**: deneme kaydına girmez, FDR ailesini büyütmez. Kullanıcı tarifi
görüp "Test et"e bastığında zincir kendi hipotezi olarak ölçülür (motor hakemdir).

Hisse: soru açık bir soru sayılır; soruda kodu ya da tam adı geçen hisseler (ve sadece onlar) istemde listelenir ve
zincirde kabul edilir. Diğer bütün hisseler reddedilir; böylece model rastgele hisse seçemez, istem de kısa kalır.
"""

from __future__ import annotations

import re
from collections.abc import Callable

import pandas as pd

from vela.causal import propose, sectors

STOCK_GROUP = "Sorudaki hisseler"
NOTE = ("Gemini soruyu zincire çevirdi; bu bir ölçüm değildir ve deneme sayılmadı. Tarifi kontrol et, sonra "
        "\"Test et\" ile motor ölçsün.")


def _root(symbol: str) -> str:
    return str(symbol).split(".")[0].upper()


def _fold(text: str) -> str:
    """Türkçe harf farkını yok sayan küçük harf: İ/I/ı/i aynı sayılır ("Türk Hava Yolları" = "TURK HAVA YOLLARI")."""
    text = text.replace("İ", "i").replace("I", "i").lower().replace("ı", "i").replace("\u0307", "")
    return text.translate(str.maketrans("çğöşü", "cgosu"))


def mentioned_stocks(question: str, symbols: pd.DataFrame | None) -> set[str]:
    """Soruda kodu BÜYÜK HARFLE (THYAO) ya da tam adı (Pegasus, pegasus) geçen hisselerin kapanış sütunları.

    Kod sadece büyük harfle ve ayrı kelime olarak yazılırsa sayılır: "bizim", "denge" gibi sıradan kelimeler BIZIM,
    DENGE hissesi sayılmaz. Tek harfli kodlar (ör. ABD'de "A", "O") hiç sayılmaz; o hisse tam adıyla sorulur.
    """
    if symbols is None or not question:
        return set()
    found = set()
    folded = _fold(question)
    for row in symbols[symbols["asset_class"] == "hisse"].itertuples(index=False):
        root = _root(row.symbol)
        if len(root) >= 2 and re.search(rf"(?<![\w]){re.escape(root)}(?![\w])", question):
            found.add(f"close:{row.symbol}")
            continue
        name = getattr(row, "name", None)
        if (isinstance(name, str) and len(name.strip()) >= 4 and name.strip().upper() != root
                and re.search(rf"(?<![\w]){re.escape(_fold(name.strip()))}(?![\w])", folded)):
            found.add(f"close:{row.symbol}")
    return found


def guide_for(panel: pd.DataFrame, question: str, symbols: pd.DataFrame | None) -> tuple[propose.Guide, list[str]]:
    """İstemdeki sütunlar: sektörler, endeks/emtia/döviz/tahvil, dış seriler, takvim + sorudaki hisseler."""
    guide = propose.allowed_columns(panel, symbols, allow_stocks=False)
    stocks = sorted(c for c in mentioned_stocks(question, symbols) if c in panel.columns)
    if stocks:
        names = {}
        if symbols is not None:
            names = {f"close:{r.symbol}": propose._label(r) for r in symbols.itertuples(index=False)}
        guide = {STOCK_GROUP: [(c, names.get(c, c)) for c in stocks], **guide}
    return guide, stocks


def build_prompt(question: str, guide: propose.Guide) -> str:
    columns = "\n".join(f"{title}:\n" + "\n".join(f"- {c} ({desc})" for c, desc in items)
                        for title, items in guide.items())
    return f"""Sen bir makroekonomi ve piyasa araştırmacısısın. Kullanıcının sorusunu, bir istatistik motorunun
ölçebileceği TEK BİR nedensellik zincirine çeviriyorsun. Sonucu tahmin etme ve geçmişte gördüğün fiyat hareketlerini
ezberden yazma: sadece sorunun anlattığı yolu, ekonomik mekanizmasıyla, en sade biçimde tarif et.

- Soru bir neden ve bir sonuç söylüyorsa ara adımı sadece mekanizma gerektiriyorsa ekle (en az 2 adım şartı için
  en makul aracıyı seç).
- Soruda hisse geçiyorsa son adım o hisse olsun; hissenin piyasadan bağımsız hareketi soruluyorsa "market" olarak
  borsasının endeksini ver.
- Soru ölçülemiyorsa (listede uygun sütun yoksa) en yakın ölçülebilir zinciri ver ve mekanizmada bunu belirt.

Kullanıcının sorusu: {question}

{propose.FORMAT}
Kullanılabilir sütunlar:
{columns}

Görev: tek bir zincir ver (listede tek eleman).
"""


def translate(panel: pd.DataFrame, question: str, ask: Callable[[str], str], *,
              symbols: pd.DataFrame | None = None) -> dict:
    """Soruyu tek zincire çevirir. Döner: {"spec", "mechanism", "stocks", "rejected", "note"}.

    Geçerli zincir yoksa ValueError (nedenleriyle). Deneme kaydına hiçbir şey yazılmaz.
    """
    if symbols is not None and not sectors.sector_columns(panel):
        panel = sectors.add_sector_series(panel, symbols)
    guide, stocks = guide_for(panel, question, symbols)
    allowed_stocks = set(stocks)
    others = propose.stock_columns(symbols) - allowed_stocks if symbols is not None else None
    text = propose.ask_chains(ask, build_prompt(question, guide))
    chains, rejected = propose.parse_chains(text, guide, stock_columns=others)
    if not chains:
        reasons = "; ".join(str(item["reason"]) for item in rejected) or "cevap boş"
        raise ValueError(f"Soru zincire çevrilemedi: {reasons}")
    first = chains[0]
    return {"spec": first["spec"], "mechanism": first["mechanism"], "stocks": stocks, "rejected": rejected,
            "note": NOTE}
