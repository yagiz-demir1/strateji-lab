"""İngiltere şirket bildirimleri: FCA National Storage Mechanism (NSM) başlıkları (Yağız 10.12).

Haber arşivine (`data/news.py`) `nsm` kaynağı olarak girer (tür: `sirket`). Kurallar:
- Seyrek ve az istek: bir çalışma en yeni bildirimleri `PAGE_SIZE`'lık sayfalarla okur, son `LOOKBACK_HOURS` (36) saate (gece ve hafta sonu boşluğu kapansın)
  inince ya da `MAX_PAGES` sayfada durur; sayfalar arasında `PAUSE` saniye beklenir. (Arama sayfasının kullandığı
  uç nokta: `api.data.fca.org.uk/search?index=nsm-search`; belgesiz, biçimi değişirse okuma hata verir.)
- FCA kullanım şartları ana sayfa dışına bağlantı vermeyi yasaklar: her satırın bağlantısı `LINK` (ana sayfa); satır
  NSM'nin bildirim numarasıyla (`disclosure_id`, arşivde `key`) ayrılır. Bildirim metni indirilmez.
- Sadece izlenen LSE hisseleri: NSM'de sembol yok, şirket adı var. Adlar sadeleştirilip (büyük harf, noktalama ve
  PLC / GROUP / HOLDINGS / LIMITED gibi ekler atılır) `veri/semboller.csv` adlarıyla birebir eşlenir. Başlık
  "SEMBOL NSM başlığı" (ör. "AZN.L Transaction in Own Shares"). Fon değer bildirimleri (NAV) alınmaz.
"""

from __future__ import annotations

import json
import re
import time
import urllib.request
from collections.abc import Callable

import pandas as pd

SEARCH_URL = "https://api.data.fca.org.uk/search?index=nsm-search"
LINK = "https://data.fca.org.uk/"
PAGE_SIZE = 500
MAX_PAGES = 3
LOOKBACK_HOURS = 36
PAUSE = 2.0
MAX_BYTES = 20_000_000
SKIP_TYPES = {"NAV", "PFT"}  # fon değeri, tahvil/ürün "Final Terms" (aynı adlı borç ihraççısı hisseye yazılmasın)
SUFFIXES = {"PLC", "GROUP", "HOLDINGS", "HOLDING", "LIMITED", "LTD", "THE", "COMPANY", "CO", "AND", "INTERNATIONAL"}
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; vela/1.0; +https://github.com/yagiz-demir1/vela)",
           "Accept": "application/json", "Content-Type": "application/json"}

Post = Callable[[str, dict], bytes | str]


def default_post(url: str, body: dict) -> bytes:
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers=HEADERS, method="POST")
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 (sabit resmi adres)
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("NSM cevabı çok büyük")
    return data


def simple_name(name: str) -> str:
    """'ASTRAZENECA PLC' ve 'AstraZeneca' → 'ASTRAZENECA'; '3i Group plc' → '3I'."""
    text = re.sub(r"\(.*?\)", " ", str(name or "")).upper().replace("&", " AND ").replace(".", "")  # P.L.C. → PLC
    words = re.sub(r"[^A-Z0-9 ]", " ", text).split()
    kept = [w for w in words if w not in SUFFIXES]
    return " ".join(kept or words)


def lse_names(symbols: pd.DataFrame) -> dict[str, str]:
    """Sadeleştirilmiş ad → sembol (izlenen LSE hisseleri). İki hisse aynı ada düşerse ikisi de alınmaz."""
    rows = symbols[(symbols["exchange"] == "LSE") & (symbols["asset_class"] == "hisse")]
    found: dict[str, str | None] = {}
    for symbol, name in zip(rows["symbol"], rows["name"]):
        key = simple_name(name)
        if key:
            found[key] = None if key in found and found[key] != symbol else symbol
    return {key: symbol for key, symbol in found.items() if symbol}


def body(page: int) -> dict:
    return {"from": page * PAGE_SIZE, "size": PAGE_SIZE, "sort": "publication_date", "sortorder": "desc",
            "criteriaObj": None}


def _utc(value) -> str:
    """Saat dilimi varsa o (NSM 'Z' gönderiyor), yoksa Londra saati; okunamazsa boş."""
    try:
        moment = pd.Timestamp(str(value or ""))
        if pd.isna(moment):
            return ""
        if moment.tzinfo is None:
            moment = moment.tz_localize("Europe/London", ambiguous=True, nonexistent="shift_forward")
        return moment.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, TypeError):
        return ""


def read(post: Post | None = None, *, names: dict[str, str] | None = None, now: pd.Timestamp | None = None,
         sleep: Callable[[float], None] = time.sleep) -> list[dict]:
    """Son saatlerin izlenen şirket bildirimleri → [{"title", "url", "published_utc", "key"}]."""
    if names is None:
        from vela.data.symbols import load_symbols

        names = lse_names(load_symbols())
    now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    now = now.tz_localize("UTC") if now.tzinfo is None else now
    since = now - pd.Timedelta(hours=LOOKBACK_HOURS)
    post = post or default_post
    items = []
    for page in range(MAX_PAGES):
        if page:
            sleep(PAUSE)
        data = json.loads(post(SEARCH_URL, body(page)))
        hits = data["hits"]["hits"]  # biçim değişirse KeyError: okuma hata sayılır
        oldest = None
        for hit in hits:
            row = hit.get("_source") or {}
            published = _utc(row.get("publication_date") or row.get("submitted_date"))
            if published:
                oldest = published if oldest is None else min(oldest, published)
            if str(row.get("type_code") or "") in SKIP_TYPES or not row.get("disclosure_id"):
                continue
            symbol = names.get(simple_name(row.get("company", "")))
            if symbol is None or not published or pd.Timestamp(published) < since:
                continue
            headline = " ".join(str(row.get("headline") or row.get("type") or "Bildirim").split())
            items.append({"title": f"{symbol} {headline}", "url": LINK, "published_utc": published,
                          "key": str(row["disclosure_id"])})
        if not hits or (oldest is not None and pd.Timestamp(oldest) < since):
            break  # boş sayfa ya da pencerenin başına inildi (sunucu sayfayı küçültse de devam edilir)
    return items
