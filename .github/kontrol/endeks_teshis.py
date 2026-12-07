"""Kaynak teşhisi (geçici; 07.12 liste genişletme): yeni endekslerin aday kaynakları GitHub'ın sunucusundan
okunuyor mu, sayfa biçimi ne? Çıktı iş akışı günlüğüne yazılır; okuyucular ve örnek sayfalar buna göre yazılır.
Bu dosya silinince iş akışındaki "Kaynak teşhisi" adımı kendiliğinden atlanır.
"""

import json
import re

import endeks_guncelle as eg


def get(url: str) -> str | None:
    try:
        text = eg.fetch_url(url)
    except Exception as error:  # teşhis: her hata yazılır
        print(f"HATA {url}: {error}")
        return None
    print(f"OK {len(text)} bayt: {url}")
    return text


def dump(label: str, data) -> None:
    print(f"{label} {json.dumps(data, ensure_ascii=False, separators=(',', ':'))}")


def tables(label: str, text: str, min_rows: int = 30, max_rows: int = 300, columns: int = 5) -> None:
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


def section(title: str) -> None:
    print(f"\n===== {title} =====")


def main() -> None:
    section("BIST 100")
    kap = get(eg.URLS["kap_endeksler"])
    members = []
    if kap:
        print("  KAP'taki endeks kodları:", sorted(set(re.findall(r'\\"code\\":\\"(X[A-Z0-9]+)\\"', kap)))[:80])
        try:
            members = eg.parse_kap_index(kap, "XU100")
            print(f"  XU100: {len(members)} pay")
            dump("KAP_XU100", [[m.code, m.name] for m in members])
        except Exception as error:
            print(f"  HATA XU100: {error}")
    sektor = get(eg.URLS["kap_sektorler"])
    if sektor and members:
        sectors = eg.parse_kap_sectors(sektor)
        dump("KAP_SEKTOR", {m.code: sectors.get(m.code) for m in members})
    for url in ("https://finans.mynet.com/borsa/endeks/xu100-bist-100/endekshisseleri/",):
        text = get(url)
        if text:
            found = eg.parse_mynet(text)
            print(f"  mynet: {len(found)} pay")
            dump("MYNET_XU100", [[m.code, m.name] for m in found])

    section("S&P 100")
    for label, url in (("WIKI_SP100", "https://en.wikipedia.org/api/rest_v1/page/html/S%26P_100"),
                       ("SA_SP100", "https://stockanalysis.com/list/sp-100-stocks/"),
                       ("SLICK_SP100", "https://www.slickcharts.com/sp100")):
        text = get(url)
        if text:
            tables(label, text)

    section("MDAX")
    for label, url in (("WIKI_MDAX", "https://de.wikipedia.org/api/rest_v1/page/html/MDAX"),
                       ("ONVISTA_MDAX", "https://www.onvista.de/index/einzelwerte/MDAX-Index-323547")):
        text = get(url)
        if not text:
            continue
        if label.startswith("ONVISTA"):
            try:
                found = eg.parse_onvista(text)
                print(f"  onvista: {len(found)} pay")
                dump(label, [[m.code, m.name] for m in found])
            except Exception as error:
                print(f"  HATA onvista: {error}")
                print("  başlık:", re.findall(r"<title>(.*?)</title>", text)[:1])
        else:
            tables(label, text)

    section("FTSE 100")
    for label, url in (("WIKI_FTSE", "https://en.wikipedia.org/api/rest_v1/page/html/FTSE_100_Index"),
                       ("SA_FTSE", "https://stockanalysis.com/list/ftse-100/"),
                       ("HL_FTSE", "https://www.hl.co.uk/shares/stock-market-summary/ftse-100")):
        text = get(url)
        if text:
            tables(label, text)

    section("Nikkei 225")
    text = get("https://en.wikipedia.org/api/rest_v1/page/html/Nikkei_225")
    if text:
        tables("WIKI_N225", text)
        codes = re.findall(r"TYO[^0-9]{1,200}?(\d{4})\b", text)
        print(f"  'TYO … NNNN' eşleşmesi: {len(codes)}; farklı: {len(set(codes))}; ilkler: {codes[:8]}")
        first = text.find("TYO")
        print("  örnek:", text[max(0, first - 400):first + 400].replace("\n", " "))
    text = get("https://indexes.nikkei.co.jp/en/nkave/index/component?idx=nk225")
    if text:
        tables("NIKKEI_N225", text, min_rows=3)
        codes = re.findall(r">\s*(\d{4})\s*<", text)
        print(f"  4 haneli kod: {len(codes)}; farklı: {len(set(codes))}; ilkler: {codes[:8]}")
        first = text.find(codes[0]) if codes else 0
        print("  örnek:", text[max(0, first - 600):first + 600].replace("\n", " "))


if __name__ == "__main__":
    main()
