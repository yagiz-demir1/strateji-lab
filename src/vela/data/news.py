"""Haber başlığı arşivi: resmi kurumların duyuru başlıkları, bağlantısı ve zamanı (gece veri hazırlama 3. parça, 08.12).

Nedensellik ve ileride dil modeliyle haber değerlendirmesi "o gün ne biliniyordu" sorusuna dayanır; ücretsiz kaynaklar
geçmiş başlıkları sunmaz, o yüzden arşiv ne kadar erken başlarsa o kadar uzun olur. GitHub birkaç saatte bir
çalıştırır; iş akışı ve arşiv gizli `yagiz-demir1/vela-veri` deposunun `kayit/haberler` dalındadır.

Kurallar:
- Sadece resmi kurumların RSS/Atom akışları (merkez bankaları, enerji idaresi). Yalnızca başlık, bağlantı, yayın
  zamanı saklanır; metin saklanmaz (uygulama ileride topluluğa açılacak: başkasının içeriği dağıtılmaz).
- Arşive sadece eklenir: bir satır ilk görüldüğü gibi kalır (başlık sonradan değişse de). `first_seen_utc` satırın
  ilk görüldüğü an: yayın zamanı olmayan ya da geriye tarihlenen duyuruda "o gün biliniyor muydu" buna göre sorulur.
- Bir kaynak okunamazsa diğerleri yine kaydedilir; kaynakların yarısından fazlası düşerse çıkış kodu 1.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path

from vela.data.atomic import atomic_write_text

COLUMNS = ("id", "source", "title", "url", "published_utc", "first_seen_utc")
MAX_TITLE = 300
MAX_BYTES = 5_000_000
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; vela/1.0; +https://github.com/yagiz-demir1/vela)",
           "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"}

SOURCES = {
    "tcmb_basin": {"title": "TCMB basın duyuruları", "country": "TR",
                   "url": "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Bottom+Menu/Diger/RSS/Basin+Duyurulari"},
    "tcmb_ppk": {"title": "TCMB PPK kararları", "country": "TR",
                 "url": "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Bottom+Menu/Diger/RSS/PPK+Kararlari"},
    "fed": {"title": "Fed basın duyuruları", "country": "US", "url": "https://www.federalreserve.gov/feeds/press_all.xml"},
    "ecb": {"title": "ECB basın duyuruları", "country": "EA", "url": "https://www.ecb.europa.eu/rss/press.html"},
    "boe": {"title": "Bank of England haberleri", "country": "GB", "url": "https://www.bankofengland.co.uk/rss/news"},
    "boj": {"title": "Bank of Japan yenilikler", "country": "JP", "url": "https://www.boj.or.jp/en/rss/whatsnew.xml"},
    "eia": {"title": "ABD Enerji Bilgi İdaresi (EIA) günlük", "country": "US",
            "url": "https://www.eia.gov/rss/todayinenergy.xml"},
}

Fetch = Callable[[str], str]


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _child(element, name: str):
    for child in element:
        if _local(child.tag) == name:
            return child
    return None


def _text(element, name: str) -> str:
    child = _child(element, name)
    return (child.text or "").strip() if child is not None else ""


def _utc(value: str) -> str:
    """RFC 822 (RSS 2.0) ya da ISO 8601 (Atom, RSS 1.0) → `YYYY-AA-GGTSS:DD:SSZ`; okunamazsa boş."""
    value = value.strip()
    if not value:
        return ""
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        try:
            moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return ""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _clean_title(raw: str) -> str:
    title = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", raw or ""))).strip()
    return title[:MAX_TITLE]


def parse_feed(text: str) -> list[dict]:
    """RSS 2.0, RSS 1.0 (RDF) ya da Atom → [{"title", "url", "published_utc"}]; akış değilse `ValueError`."""
    try:
        root = ET.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    except ET.ParseError as error:
        raise ValueError(f"akış okunamadı: {error}") from error
    kind = _local(root.tag)
    if kind not in ("rss", "RDF", "feed"):
        raise ValueError(f"RSS/Atom değil (kök: {kind})")
    items = []
    for element in root.iter():
        name = _local(element.tag)
        if name == "item":
            title = _clean_title(_text(element, "title"))
            url = _text(element, "link")
            published = _utc(_text(element, "pubDate") or _text(element, "date"))
        elif name == "entry":
            title = _clean_title(_text(element, "title"))
            links = [child for child in element if _local(child.tag) == "link"]
            preferred = [link for link in links if link.get("rel", "alternate") == "alternate"] or links
            url = (preferred[0].get("href") or "").strip() if preferred else ""
            published = _utc(_text(element, "published") or _text(element, "updated"))
        else:
            continue
        if title and url:
            items.append({"title": title, "url": url, "published_utc": published})
    return items


def row_id(source: str, url: str) -> str:
    return hashlib.sha1(f"{source}|{url}".encode("utf-8")).hexdigest()[:16]


def merge(old: list[dict], new: Iterable[dict], *, now: str) -> list[dict]:
    """Eski satırlar aynen; daha önce görülmemiş (kaynak, bağlantı) çiftleri sona eklenir."""
    rows = list(old)
    seen = {row["id"] for row in rows}
    for item in new:
        key = row_id(item["source"], item["url"])
        if key in seen:
            continue
        seen.add(key)
        rows.append({"id": key, "source": item["source"], "title": item["title"], "url": item["url"],
                     "published_utc": item.get("published_utc", ""), "first_seen_utc": now})
    return rows


def load(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def save(rows: list[dict], path: str | Path) -> None:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows({col: row.get(col, "") for col in COLUMNS} for row in rows)
    atomic_write_text(path, buffer.getvalue(), newline="")


def default_fetch(url: str) -> str:
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 (sabit resmi adresler)
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("akış çok büyük")
    return data.decode("utf-8", errors="replace")


def run(path: str | Path, *, fetch: Fetch | None = None, now: str | None = None,
        sources: Iterable[str] | None = None) -> dict:
    """Kaynakları okur, arşive ekler, özet döndürür."""
    fetch = fetch or default_fetch
    now = now or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    codes = list(sources) if sources is not None else list(SOURCES)
    old = load(path)
    found, failed, counts = [], {}, {}
    for code in codes:
        try:
            items = parse_feed(fetch(SOURCES[code]["url"]))
        except Exception as error:  # bir kaynak diğerlerini durdurmaz
            failed[code] = f"{type(error).__name__}: {error}"[:300]
            continue
        counts[code] = len(items)
        found.extend({"source": code, **item} for item in items)
    rows = merge(old, found, now=now)
    if len(rows) != len(old) or not Path(path).is_file():
        save(rows, path)
    return {"time": now, "new": len(rows) - len(old), "total": len(rows), "items": counts, "failed": failed,
            "sources": len(codes)}


def exit_code(summary: dict) -> int:
    """1: kaynakların yarısından fazlası okunamadı."""
    return 1 if summary["sources"] == 0 or len(summary["failed"]) * 2 > summary["sources"] else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Resmi kurumların duyuru başlıklarını arşive ekler.")
    parser.add_argument("--dosya", default="haberler.csv", help="arşiv dosyası (CSV)")
    args = parser.parse_args(argv)
    summary = run(args.dosya)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return exit_code(summary)


if __name__ == "__main__":
    sys.exit(main())
