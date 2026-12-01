"""Faz 1 bitme şartının gerçek veriyle kontrolü (ve yeni seçeneklerin gerçek veride denenmesi).

Çekirdek evrendeki her varlıkta parametresiz çalışabilen bütün stratejileri (yerleşikler, eklentiler ve atölye
kartları; G-072) gerçek (yfinance) fiyatlarla çalıştırır ve
sonuçları tek bir Markdown tablosuna yazar. Testlerin parçası değildir (internete çıkar);
GitHub Actions'ta elle çalıştırılır: .github/workflows/gercek-veri.yml

Seçenekler (29.11): --islem kapanis|acilis (G-056), --odunc-bps (G-057), --para-birimi yerel|USD (G-058).
Varsayılandan farklı bir seçenek verilirse her satırda varsayılan ayarın Sharpe'ı da yazılır (karşılaştırma).
Her satır hesaplanır hesaplanmaz yazılır; iş akışının günlüğünden canlı izlenebilir, yarıda durdurulursa o ana
kadarki satırlar kalır.
"""

import argparse
import sys
from datetime import date

from stratlab.data.universe import UNIVERSE
from stratlab.strategies.card_strategies import load_card_strategies, runnable_strategies
from stratlab.strategies.registry import load_plugins
from stratlab.ui.logic import run_selected


def pct(value: float) -> str:
    return "–" if value != value else f"{value * 100:.1f}"


def num(value: float) -> str:
    return "–" if value is None or value != value else f"{value:.2f}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("start", nargs="?", default="2015-01-01")
    parser.add_argument("--islem", choices=["kapanis", "acilis"], default="kapanis")
    parser.add_argument("--odunc-bps", type=float, default=0.0)
    parser.add_argument("--para-birimi", choices=["yerel", "USD"], default="yerel")
    args = parser.parse_args(argv)

    end = date.today().isoformat()
    options = {
        "execution": "next_open" if args.islem == "acilis" else "close",
        "borrow_bps": args.odunc_bps,
        "base_currency": "USD" if args.para_birimi == "USD" else "local",
    }
    compare = options != {"execution": "close", "borrow_bps": 0.0, "base_currency": "local"}

    def out(line: str) -> None:
        print(line, flush=True)

    out(f"## Gerçek veri kontrolü ({args.start} – {end}, maliyet 10 bps)")
    out("")
    out(f"Seçenekler: işlem {args.islem}, ödünç {args.odunc_bps:g} bps, para birimi {args.para_birimi}.")
    out("")
    header = "| Grup | Varlık | Strateji | Strateji getirisi (%) | Al-tut getirisi (%) | Sharpe | İşlem |"
    rule = "| --- | --- | --- | ---: | ---: | ---: | ---: |"
    if compare:
        header += " Sharpe (varsayılan) | Fark |"
        rule += " ---: | ---: |"
    out(header)
    out(rule)

    load_plugins()
    load_card_strategies()
    strategies = runnable_strategies()
    errors, diffs = 0, []
    for group, tickers in UNIVERSE.items():
        for ticker in tickers:
            for name in strategies:
                try:
                    result = run_selected(ticker, name, args.start, end, 10.0, cache_dir=".cache/prices", **options)
                    m = result["metrics"]
                    line = (f"| {group} | {ticker} | {name} | {pct(m['Toplam Getiri'])} | "
                            f"{pct(m['Al-tut Toplam Getiri'])} | {num(m['Sharpe Oranı'])} | {m['İşlem Sayısı']} |")
                    if compare:
                        base = run_selected(ticker, name, args.start, end, 10.0, cache_dir=".cache/prices")
                        base_sharpe = base["metrics"]["Sharpe Oranı"]
                        diff = m["Sharpe Oranı"] - base_sharpe
                        if diff == diff:
                            diffs.append(diff)
                        line += f" {num(base_sharpe)} | {num(diff)} |"
                    out(line)
                except Exception as err:  # bir varlıktaki hata diğerlerini durdurmasın
                    errors += 1
                    out(f"| {group} | {ticker} | {name} | HATA: {str(err)[:80]} | | | |" + (" | |" if compare else ""))
    out("")
    out(f"Hatalı satır: {errors} / {sum(len(t) for t in UNIVERSE.values()) * len(strategies)}")
    if diffs:
        diffs.sort()
        out(f"Sharpe farkı (seçenek − varsayılan): medyan {diffs[len(diffs) // 2]:.2f}, "
            f"en düşük {diffs[0]:.2f}, en yüksek {diffs[-1]:.2f} ({len(diffs)} satır).")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
