"""Haberler → Başlıklar (11.12, Yağız: "yapılmış ama arayüzde olmayanlar").

Başlık arşivi bu bilgisayarda: `veri/nedensellik/haberler.csv` (`VELA_NEDENSELLIK_DIR`; nedensellik ekranındaki
"Başlıkları güncelle" ile aynı dosya, biçimi `vela.data.news`). Kaynaklar: merkez bankaları ve resmi kurumlar
(RSS), şirket bildirimleri (KAP, SEC EDGAR, FCA NSM). Sadece başlık, bağlantı ve zaman vardır; metin saklanmaz.

- `GET /api/news?symbol=&kind=&source=&q=&limit=`: en yeni üstte. `symbol` sadece o şirketin bildirimleri (başlığın
  ilk kelimesi şirket kodu: KAP "THYAO …", SEC "AAPL 8-K: …", NSM "AZN.L …"). `q` başlıkta arar (Türkçe harf ve
  büyük/küçük harf farkı yok). `total` süzgeçten geçen satır sayısı (limit'ten önce).
- `POST /api/news/refresh`: gizli arşiv (anahtar varsa) + resmi akışlar + KAP/NSM (30 dakikada bir), `news_sync`.
"""

from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, Query, Request

from vela.causal import workspace
from vela.data import news, news_sync

MAX_LIMIT = 2000
_FOLD = str.maketrans("çğıöşüâîûÇĞIİÖŞÜ", "cgiosuaiucgiiosu")


def headlines_path() -> Path:
    return workspace.folder() / "haberler.csv"


def fold(text: str) -> str:
    return str(text or "").translate(_FOLD).lower()


def matches_symbol(source: str, title: str, symbol: str) -> bool:
    """Başlık bu sembolün şirket bildirimi mi? Sadece şirket kaynakları; ilk kelime sembol ya da eki atılmış hâli."""
    if news.kind_of(source) != "sirket" or not symbol:
        return False
    first = str(title or "").split(" ", 1)[0].upper()
    symbol = symbol.upper()
    return first in {symbol, symbol.split(".", 1)[0]}


def _row(raw: dict) -> dict:
    code = raw.get("source", "")
    known = news.SOURCES.get(code)
    return {"id": raw.get("id", ""), "source": code, "source_title": known.title if known else code,
            "kind": news.kind_of(code), "title": raw.get("title", ""), "url": raw.get("url", ""),
            "time": raw.get("published_utc") or raw.get("first_seen_utc") or ""}


def register_news_routes(app: FastAPI, *, check_own_page: Callable[[Request], None],
                         news_fetch=None, news_refresh: Callable[[Path], dict] | None = None) -> None:
    @app.get("/api/news")
    def news_list(symbol: str = "", kind: str = "", source: str = "", q: str = "",
                  limit: int = Query(300, ge=1, le=MAX_LIMIT)) -> dict:
        rows = [_row(raw) for raw in news.load(headlines_path())]
        if kind:
            rows = [row for row in rows if row["kind"] == kind]
        if source:
            rows = [row for row in rows if row["source"] == source]
        if symbol:
            rows = [row for row in rows if matches_symbol(row["source"], row["title"], symbol)]
        needle = fold(q).strip()
        if needle:
            rows = [row for row in rows if needle in fold(row["title"])]
        rows.sort(key=lambda row: row["time"], reverse=True)
        return {"rows": rows[:limit], "total": len(rows), "kinds": news.KINDS,
                "sources": [{"code": code, "title": item.title, "kind": item.kind}
                            for code, item in news.SOURCES.items()]}

    @app.post("/api/news/refresh")
    def news_refresh_route(request: Request) -> dict:
        check_own_page(request)
        try:
            summary = (news_refresh or partial(news_sync.refresh, fetch=news_fetch))(headlines_path())
        except OSError as error:
            return {"note": "", "warning": f"Başlıklar güncellenemedi: {error}"}
        failed = {code: reason for code, reason in summary["failed"].items() if code not in news_sync.COMPANY_SOURCES}
        warning = ("Okunamayan başlık kaynakları: " + "; ".join(f"{code} ({reason})" for code, reason in failed.items())
                   if failed else None)
        return {"note": news_sync.note(summary), "warning": warning}
