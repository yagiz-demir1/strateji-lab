"""İleri test günlüğü API'si (06.12; günlük ve hesap `vela.forward.journal`, G-053).

GitHub her iş günü akşamı beş klasik stratejinin o günkü sinyalini her varlık için kaydeder
(`.github/workflows/ileri-gunluk.yml`, `kayit/ileri` dalındaki `gunluk.csv`). Geriye dönük testten farkı:
sinyal o gün bilinen fiyatla yazılır ve sonradan değiştirilmez; yani stratejilerin "gerçek zamanlı" sonucudur.

- `GET /api/forward?refresh=false`: günlüğün özeti. Dosya bu bilgisayarda yoksa ya da `STALE_HOURS`'tan eskiyse
  (ya da `refresh` verilirse) önce GitHub'dan indirilir; indirilemezse eldeki dosya ve `warning` döner.
  Cevap: `available`, `first`, `last`, `days`, `strategies` (strateji başına ortalama getiri, al-tut ortalaması,
  pozisyondaki varlık sayısı ve günlük ortalama sermaye eğrisi), `rows` (varlık × strateji: bugünkü pozisyon,
  günlük başından beri getiri ve al-tut).
Dosya: `veri/ileri/gunluk.csv` (`VELA_ILERI_DOSYASI` ile değişir).
"""

import os
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Callable

import pandas as pd
from fastapi import FastAPI, Query

from vela.data.symbols import get_symbol
from vela.forward.journal import forward_equity
from vela.metrics import finite_or_none

JOURNAL_URL = "https://raw.githubusercontent.com/yagiz-demir1/vela/kayit/ileri/gunluk.csv"
DEFAULT_PATH = Path("veri") / "ileri" / "gunluk.csv"
STALE_HOURS = 3
COLUMNS = ("asof", "ticker", "strategy", "params", "position", "close")
TITLES = {"ma_crossover": "Ortalama kesişimi (50/200)", "rsi_reversion": "RSI dönüşü (14)",
          "momentum_12_1": "Momentum (12-1 ay)", "bollinger_breakout": "Bollinger kırılımı (20, 2)",
          "macd": "MACD (12, 26, 9)"}


def journal_path() -> Path:
    return Path(os.environ.get("VELA_ILERI_DOSYASI") or DEFAULT_PATH)


def fetch_journal() -> str:
    """Günlüğü GitHub'dan indirir (depo herkese açık; kimlik gerekmez)."""
    request = urllib.request.Request(JOURNAL_URL, headers={"User-Agent": "Vela"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8")


def save_journal(text: str, path: Path) -> None:
    """İndirilen metni doğrulayıp yazar: başlık satırı beklenen sütunları taşımalı (ör. hata sayfası yazılmasın)."""
    header = text.split("\n", 1)[0].strip().split(",")
    missing = [column for column in COLUMNS if column not in header]
    if missing:
        raise ValueError(f"İndirilen günlük beklenen biçimde değil (eksik sütun: {', '.join(missing)}).")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
        os.replace(temp, path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


def _name(ticker: str) -> str:
    try:
        return get_symbol(ticker)["name"]
    except KeyError:
        return ticker


def summarize(path: Path) -> dict:
    """Günlük dosyasından özet (dosya yoksa ya da boşsa `available: False`)."""
    empty = {"available": False, "first": None, "last": None, "days": 0, "strategies": [], "rows": []}
    if not path.is_file() or path.stat().st_size == 0:
        return empty
    journal = pd.read_csv(path, dtype={"params": str})
    if journal.empty:
        return empty
    equity = forward_equity(path)
    equity["asof"] = pd.to_datetime(equity["asof"])
    keys = ["ticker", "strategy", "params"]
    last_equity = equity.sort_values("asof").groupby(keys, sort=False).tail(1).set_index(keys)
    journal = journal.sort_values("asof")
    counts = journal.groupby(keys, sort=False).size()
    rows = []
    for key, record in journal.groupby(keys, sort=False).tail(1).set_index(keys).iterrows():
        ticker, strategy, params = key
        rows.append({
            "ticker": ticker, "name": _name(ticker), "strategy": strategy,
            "title": TITLES.get(strategy, strategy), "params": params,
            "position": finite_or_none(record["position"]), "close": finite_or_none(record["close"]),
            "asof": str(record["asof"])[:10], "days": int(counts[key]),
            "strat_return": finite_or_none(last_equity.at[key, "strat_equity"] - 1),
            "bench_return": finite_or_none(last_equity.at[key, "bench_equity"] - 1),
        })
    last_day = journal["asof"].max()
    strategies = []
    for strategy, group in equity.groupby("strategy", sort=False):
        curve = group.groupby("asof")[["strat_equity", "bench_equity"]].mean().sort_index()
        own = [row for row in rows if row["strategy"] == strategy]
        current = [row for row in own if row["asof"] == str(last_day)[:10]]
        strategies.append({
            "strategy": strategy, "title": TITLES.get(strategy, strategy), "count": len(own),
            "in_position": sum(1 for row in current if row["position"]),
            "strat_return": finite_or_none(curve["strat_equity"].iloc[-1] - 1),
            "bench_return": finite_or_none(curve["bench_equity"].iloc[-1] - 1),
            "curve": [{"date": day.date().isoformat(), "strat": float(s), "bench": float(b)}
                      for day, s, b in zip(curve.index, curve["strat_equity"], curve["bench_equity"])],
        })
    days = sorted(journal["asof"].astype(str).str[:10].unique())
    return {"available": True, "first": days[0], "last": days[-1], "days": len(days),
            "strategies": strategies, "rows": rows}


def register_forward_routes(app: FastAPI, *, fetch: Callable[[], str] | None = None) -> None:
    fetch = fetch or fetch_journal

    @app.get("/api/forward")
    def forward(refresh: bool = Query(False)) -> dict:  # async değil: indirme bekletmesin
        path = journal_path()
        warning = None
        stale = not path.is_file() or time.time() - path.stat().st_mtime > STALE_HOURS * 3600
        if refresh or stale:
            try:
                save_journal(fetch(), path)
            except Exception as exc:  # internet yoksa eldeki günlük gösterilir
                warning = f"Günlük GitHub'dan alınamadı: {exc}"
        try:
            summary = summarize(path)
        except Exception as exc:
            return {"available": False, "first": None, "last": None, "days": 0, "strategies": [], "rows": [],
                    "warning": f"Günlük okunamadı: {exc}"}
        return {**summary, "warning": warning}
