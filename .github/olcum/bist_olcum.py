"""Geçici ölçüm 2: İş Yatırım kalem kodları ve geçmiş derinliği (birleştirilmeyecek)."""
import json, time, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; vela/1.0)", "Accept": "application/json"}
MALI = "https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx/MaliTablo"


def mali(code, group, periods):
    p = {"companyCode": code, "exchange": "TRY", "financialGroup": group}
    for i, (y, m) in enumerate(periods, 1):
        p[f"year{i}"], p[f"period{i}"] = y, m
    t = time.time()
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(MALI + "?" + urllib.parse.urlencode(p), headers=UA),
                                        timeout=60) as r:
                return json.loads(r.read().decode("utf-8-sig")).get("value") or [], round(time.time() - t, 1)
        except Exception as e:  # noqa: BLE001
            print("hata", code, periods[0], type(e).__name__)
    return [], round(time.time() - t, 1)


rows, dt = mali("THYAO", "XI_29", [(2024, 12), (2023, 12), (2022, 12), (2021, 12)])
for r in rows:
    c = str(r.get("itemCode"))
    if c in ("1A", "1AA", "1B", "1BL", "2A", "2B", "2O", "2OA", "4C", "4CB", "4CAI", "3D", "3DF", "3C") or c.startswith("2OC") or c.startswith("2OB"):
        print("kod", c, "|", r.get("itemDescTr"), "|", r.get("itemDescEng"), "|", r.get("value1"))
for code in ("THYAO", "ASELS", "BIMAS"):
    for start in (2020, 2016, 2012, 2008, 2004):
        rows, dt = mali(code, "XI_29", [(start - i, 12) for i in range(4)])
        filled = [sum(1 for r in rows if r.get(f"value{i}") not in (None, "", "NaN")) for i in range(1, 5)]
        print("derinlik", code, start, "dolu kalem/yıl", filled, f"{dt}s")
    rows, dt = mali(code, "XI_29", [(2010, 3), (2010, 6), (2010, 9), (2010, 12)])
    print("ceyrek2010", code, [sum(1 for r in rows if r.get(f"value{i}") not in (None, "", "NaN")) for i in range(1, 5)])
