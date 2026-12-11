"""Geçici ölçüm: İş Yatırım MaliTablo ve KAP erişimi (birleştirilmeyecek)."""
import json, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (compatible; vela/1.0)", "Accept": "application/json"}
MALI = "https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx/MaliTablo"


def get(url, timeout=60, headers=UA):
    t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
            body = r.read()
            return r.status, round(time.time() - t, 1), body
    except Exception as e:  # noqa: BLE001
        return type(e).__name__ + ":" + str(e)[:80], round(time.time() - t, 1), b""


def mali(code, group, years):
    p = {"companyCode": code, "exchange": "TRY", "financialGroup": group}
    for i, y in enumerate(years, 1):
        p[f"year{i}"], p[f"period{i}"] = y, 12
    s, dt, body = get(MALI + "?" + urllib.parse.urlencode(p))
    n = 0
    if body:
        try:
            n = len(json.loads(body.decode("utf-8-sig")).get("value") or [])
        except Exception:  # noqa: BLE001
            n = -1
    return f"{code} {group} {years[0]}: status={s} {dt}s rows={n}"


print("ana sayfa", get("https://www.isyatirim.com.tr/tr-tr/Sayfalar/default.aspx", headers={"User-Agent": "Mozilla/5.0"})[:2])
print("hisse fiyat", get("https://www.isyatirim.com.tr/_layouts/15/Isyatirim.Website/Common/Data.aspx/HisseTekil?hisse=THYAO&startdate=01-12-2026&enddate=10-12-2026")[:2])
# sıralı
for code, group in [("THYAO", "XI_29"), ("AKBNK", "UFRS_K"), ("ASELS", "XI_29")]:
    print("sıralı", mali(code, group, [2024, 2023, 2022, 2021]))
# eski yıllar (derinlik)
for years in ([2016, 2015, 2014, 2013], [2012, 2011, 2010, 2009], [2008, 2007, 2006, 2005]):
    print("derinlik", mali("THYAO", "XI_29", years))
# paralel 8
codes = ["BIMAS", "KCHOL", "SISE", "EREGL", "TUPRS", "FROTO", "TCELL", "PGSUS"]
with ThreadPoolExecutor(8) as pool:
    for line in pool.map(lambda c: mali(c, "XI_29", [2024, 2023, 2022, 2021]), codes):
        print("paralel", line)
# KAP
for url in ["https://www.kap.org.tr/tr/", "https://www.kap.org.tr/tr/api/company/generic/excel/IGS/A",
            "https://www.kap.org.tr/tr/bist-sirketler"]:
    print("kap", url, get(url, headers={"User-Agent": "Mozilla/5.0"})[:2])
