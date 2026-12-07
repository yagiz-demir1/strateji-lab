"""Kaynak teşhisi (geçici; 07.12 liste genişletme, 2. tur): S&P 100, MDAX ve Nikkei 225 için ikinci kaynak
adayları ve örnek sayfa parçaları. Çıktı iş akışı günlüğüne yazılır.
Bu dosya silinince iş akışındaki "Kaynak teşhisi" adımı kendiliğinden atlanır.
"""

import json
import re
import urllib.request

import endeks_guncelle as eg

BOT = {"User-Agent": "endeks-kontrol/1.0 (GitHub Actions; haftalik liste kontrolu)", "Accept": "*/*"}


def get(url: str, headers: dict | None = None) -> str | None:
    try:
        if headers is None:
            text = eg.fetch_url(url)
        else:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
                text = response.read().decode("utf-8", errors="replace")
    except Exception as error:  # teşhis: her hata yazılır
        print(f"HATA {url}: {str(error)[:200]}")
        return None
    print(f"OK {len(text)} bayt: {url}")
    return text


def dump(label: str, data) -> None:
    print(f"{label} {json.dumps(data, ensure_ascii=False, separators=(',', ':'))}")


def tables(label: str, text: str, min_rows: int = 30, max_rows: int = 300, columns: int = 6) -> None:
    parser = eg._Tables()
    try:
        parser.feed(text)
    except Exception as error:
        print(f"  tablo okunamadı: {error}")
        return
    print(f"  {len(parser.tables)} tablo; satır sayıları: {[len(t) for t in parser.tables][:40]}")
    for number, table in enumerate(parser.tables):
        if not min_rows <= len(table) <= max_rows:
            continue
        print(f"  tablo {number}: {len(table)} satır; başlık: {table[0][:8]}")
        dump(f"TABLO_{label}_{number}", [[cell[:60] for cell in row[:columns]] for row in table])


def raw(label: str, text: str, needle: str, before: int = 300, after: int = 1500) -> None:
    at = text.find(needle)
    print(f"HAM_{label} ({needle!r} @ {at}) " + json.dumps(text[max(0, at - before):at + after], ensure_ascii=False))


def section(title: str) -> None:
    print(f"\n===== {title} =====")


def main() -> None:
    section("S&P 100")
    text = get("https://en.wikipedia.org/api/rest_v1/page/html/S%26P_100", BOT)
    if text:
        tables("WIKI_SP100", text)
        raw("WIKI_SP100", text, ">AAPL<")
    text = get("https://en.wikipedia.org/w/index.php?title=S%26P_100&action=raw", BOT)
    if text:
        raw("WIKIHAM_SP100", text, "AAPL", 600, 900)
    text = get("https://stockanalysis.com/etf/oef/holdings/")
    if text:
        tables("SA_OEF", text)
        raw("SA_OEF", text, "AAPL")
    text = get("https://www.ishares.com/us/products/239723/ishares-sp-100-etf/1467271812596.ajax"
               "?fileType=csv&fileName=OEF_holdings&dataType=fund")
    if text:
        lines = text.splitlines()
        print(f"  iShares: {len(lines)} satır")
        dump("ISHARES_OEF", lines[:125])

    section("MDAX")
    text = get("https://en.wikipedia.org/api/rest_v1/page/html/MDAX", BOT)
    if text:
        tables("WIKIEN_MDAX", text)
        raw("WIKIEN_MDAX", text, "Aixtron")
    text = get("https://de.wikipedia.org/api/rest_v1/page/html/MDAX", BOT)
    if text:
        raw("WIKIDE_MDAX", text, "Aixtron", 1500, 1500)
    text = get("https://www.finanzen.net/index/mdax/werte")
    if text:
        tables("FINANZEN_MDAX", text)
        raw("FINANZEN_MDAX", text, "Aixtron")
    text = get("https://www.onvista.de/index/einzelwerte/MDAX-Index-323547")
    if text:
        match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', text, re.S)
        try:
            items = json.loads(match.group(1))["props"]["pageProps"]["data"]["constituents"]["list"]
            dump("ONVISTA_ILK", items[0])
            dump("ONVISTA_MDAX_ISIN", [[i["instrument"].get("symbol"), i["instrument"].get("isin"),
                                        i["instrument"].get("name")] for i in items])
        except Exception as error:
            print(f"  HATA onvista: {error}")

    section("FTSE 100")
    text = get("https://en.wikipedia.org/api/rest_v1/page/html/FTSE_100_Index", BOT)
    if text:
        raw("WIKI_FTSE", text, ">III<", 1500, 1500)
    text = get("https://www.hl.co.uk/shares/stock-market-summary/ftse-100")
    if text:
        raw("HL_FTSE", text, ">III<", 1500, 1500)

    section("Nikkei 225")
    text = get("https://en.wikipedia.org/api/rest_v1/page/html/Nikkei_225", BOT)
    if text:
        tables("WIKI_N225", text)
        codes = re.findall(r"TYO[^0-9]{1,200}?(\d{3}[0-9A-Z])\b", text)
        print(f"  'TYO … NNNN' eşleşmesi: {len(codes)}; farklı: {len(set(codes))}")
        raw("WIKI_N225", text, "TYO", 600, 1500)
        dump("WIKI_N225_KODLAR", codes)
    text = get("https://indexes.nikkei.co.jp/nkave/archives/file/nikkei_stock_average_weight_en.csv")
    if text:
        lines = text.splitlines()
        print(f"  ağırlık dosyası: {len(lines)} satır")
        dump("NIKKEI_CSV", lines[:240])
    text = get("https://stockanalysis.com/list/nikkei-225/")
    if text:
        tables("SA_N225", text)
    text = get("https://indexes.nikkei.co.jp/en/nkave/index/component?idx=nk225")
    if text:
        raw("NIKKEI_SAYFA", text, "<table", 1500, 1200)
        # Tablo başlıkları: her tablodan önceki son başlık etiketi
        parts = text.split("<table")
        heads = []
        for part in parts[:-1]:
            found = re.findall(r"<(h[1-6]|div|p|span)[^>]*>\s*([^<>]{3,60}?)\s*</\1>", part[-1500:])
            heads.append(found[-1][1] if found else None)
        dump("NIKKEI_BASLIKLAR", heads)
        parser = eg._Tables()
        parser.feed(text)
        dump("NIKKEI_TABLOLAR", [[row[:2] for row in table[1:]] for table in parser.tables])

    section("BIST 100 örnek")
    text = get("https://finans.mynet.com/borsa/endeks/xu100-bist-100/endekshisseleri/")
    if text:
        raw("MYNET", text, 'class="ft-name"', 200, 700)


if __name__ == "__main__":
    main()
