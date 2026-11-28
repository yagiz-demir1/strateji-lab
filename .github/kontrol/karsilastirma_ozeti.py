"""Toplu çalıştırma veritabanından kısa karşılaştırma özeti üretir (gerçek veri kontrolü için).

Karşılaştırma sayfasındaki (G-028) fonksiyonları kullanır; sonucu Markdown olarak yazdırır.
Kullanım: python .github/kontrol/karsilastirma_ozeti.py results/sonuclar.sqlite
"""

import sys

from stratlab.reports.format import fmt_num, fmt_pct
from stratlab.results.db import load_runs
from stratlab.ui.compare import add_deflated_sharpe, beat_count, comparison_frame, sharpe_diff_pivot


def main(db_path: str = "results/sonuclar.sqlite") -> int:
    runs = load_runs(db_path)
    frame = add_deflated_sharpe(comparison_frame(runs, period="gelistirme"), runs)
    beaten, total = beat_count(frame)
    errors = int(runs["error"].notna().sum())
    lines = [
        "## Karşılaştırma özeti (geliştirme dönemi)",
        "",
        f"- Al-tut'u Sharpe'ta geçen: **{beaten} / {total}**",
        f"- Deflated Sharpe ≥ 0,95 (deneme sayısına göre düzeltilmiş, anlamlı): **{int(frame['Anlamlı'].sum())} / {total}**",
        f"- Yeterli işlemi (≥ 30) olan satır: {int(frame['Yeterli işlem'].sum())} / {total}",
        f"- Hatalı satır: {errors}",
        "",
        "### Strateji başına",
        "",
        "| Strateji | Al-tut'u geçen | Ortalama Sharpe farkı |",
        "| --- | ---: | ---: |",
    ]
    for name, grp in frame.groupby("Strateji"):
        b, t = beat_count(grp)
        lines.append(f"| {name} | {b} / {t} | {fmt_num(grp['Sharpe farkı'].mean())} |")
    lines += ["", "### En iyi 10 (Sharpe farkına göre)", "",
              "| Varlık | Strateji | Sharpe | Al-tut Sharpe | Getiri | Al-tut getirisi | İşlem | DSR |",
              "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for _, r in frame.head(10).iterrows():
        lines.append(f"| {r['Varlık']} | {r['Strateji']} | {fmt_num(r['Sharpe'])} | {fmt_num(r['Al-tut Sharpe'])} | "
                     f"{fmt_pct(r['Strateji getirisi'])} | {fmt_pct(r['Al-tut getirisi'])} | {r['İşlem']} | {fmt_num(r['DSR'])} |")
    pivot = sharpe_diff_pivot(frame)
    lines += ["", "### Sharpe farkı (varlık × strateji)", "",
              "| Varlık | " + " | ".join(pivot.columns) + " |",
              "| --- | " + " | ".join("---:" for _ in pivot.columns) + " |"]
    for ticker, row in pivot.iterrows():
        lines.append(f"| {ticker} | " + " | ".join(fmt_num(v) for v in row) + " |")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
