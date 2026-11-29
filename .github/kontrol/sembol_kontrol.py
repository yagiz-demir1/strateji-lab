"""Sembol listesi gerçek veri kontrolü: her sembol yeni arayüzün API'sinden gerçekten açılıyor mu?

`veri/semboller.csv`'deki her sembol için `/api/candles` 1d, 1w ve 1mo zaman dilimleriyle istenir; veri
Yahoo Finance'ten indirilir (testlerden ayrı, internete çıkar). Yanlış ya da artık olmayan kodlar, boş
veri ve sunucu hataları (ör. JSON'a giremeyen NaN) burada görünür. Bir hata bile varsa çıkış kodu 1.
"""

import os
import sys
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

from stratlab.data.symbols import load_symbols
from stratlab.web.app import create_app

TIMEFRAMES = ("1d", "1w", "1mo")


def check(client, symbol: str) -> dict:
    row = {"symbol": symbol}
    for timeframe in TIMEFRAMES:
        for attempt in range(2):  # Yahoo ara sıra geçici hata veriyor; bir kez daha denenir
            response = client.get("/api/candles", params={"symbol": symbol, "timeframe": timeframe})
            if response.status_code == 200 or attempt == 1:
                break
            time.sleep(3)
        if response.status_code != 200:
            try:
                detail = response.json().get("detail", "")
            except ValueError:
                detail = response.text[:200]
            row[timeframe] = f"HATA {response.status_code}: {str(detail)[:160]}"
            continue
        candles = response.json()["candles"]
        if not candles:
            row[timeframe] = "BOŞ"
            continue
        first = time.strftime("%Y-%m-%d", time.gmtime(candles[0]["time"]))
        last = time.strftime("%Y-%m-%d", time.gmtime(candles[-1]["time"]))
        row[timeframe] = f"{len(candles)} mum ({first} … {last})"
    return row


def main() -> int:
    symbols = load_symbols()
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["STRATLAB_CACHE_DIR"] = str(Path(tmp) / "onbellek")
        client = TestClient(create_app(store_root=Path(tmp) / "depo"), raise_server_exceptions=False)
        rows = []
        for symbol in symbols["symbol"]:
            row = check(client, symbol)
            rows.append(row)
            problem = any(not str(row[tf]).split(" ")[0].isdigit() for tf in TIMEFRAMES)
            print(("SORUN " if problem else "tamam ") + " | ".join(str(row[k]) for k in ("symbol", *TIMEFRAMES)), flush=True)
            time.sleep(0.3)

    bad = [r for r in rows if any(not str(r[tf]).split(" ")[0].isdigit() for tf in TIMEFRAMES)]
    lines = [f"## Sembol kontrolü: {len(rows) - len(bad)}/{len(rows)} sorunsuz", ""]
    if bad:
        lines += ["| Sembol | 1d | 1w | 1mo |", "|---|---|---|---|"]
        lines += [f"| {r['symbol']} | {r['1d']} | {r['1w']} | {r['1mo']} |" for r in bad]
    summary = "\n".join(lines) + "\n"
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(summary)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
