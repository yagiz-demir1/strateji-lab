"""Geçici: SEC gerçek veri kontrolü (birleştirilmeyecek)."""
import pandas as pd
import yfinance as yf

from vela.data import fundamentals_pit as pit
from vela.data import sec_financials as sec

print("iletişim bilgisi var:", sec.available())
for ticker in ["AAPL", "MSFT", "JPM", "KO", "NVDA"]:
    try:
        raw = sec.source(ticker)
    except Exception as exc:  # noqa: BLE001
        print(ticker, "HATA", type(exc).__name__, str(exc)[:120])
        continue
    recs = raw["records"]
    cov = pit.coverage(recs)
    print(f"\n{ticker}: {cov['years']} yıllık, {cov['quarters']} çeyrek, ilk açıklanma {cov['first']}, son {cov['last']}")
    annual = sorted((r for r in recs if r["kind"] == "A"), key=lambda r: r["end"])
    if not annual:
        continue
    last = annual[-1]
    y = yf.Ticker(ticker)
    inc, bal = y.income_stmt, y.balance_sheet
    col = pd.Timestamp(last["end"])
    def yv(df, row):
        try:
            return float(df.loc[row, col])
        except Exception:  # noqa: BLE001
            return None
    pairs = [("revenue", yv(inc, "Total Revenue")), ("net_income", yv(inc, "Net Income")),
             ("gross_profit", yv(inc, "Gross Profit")), ("operating_income", yv(inc, "Operating Income")),
             ("equity", yv(bal, "Stockholders Equity")), ("total_assets", yv(bal, "Total Assets")),
             ("current_assets", yv(bal, "Current Assets")), ("current_liabilities", yv(bal, "Current Liabilities")),
             ("total_debt", yv(bal, "Total Debt")), ("shares", yv(bal, "Ordinary Shares Number"))]
    print(f"  son yıl {last['end']} (açıklanma {last['available']}): SEC / Yahoo / fark%")
    for key, yahoo in pairs:
        mine = last["values"].get(key)
        diff = f"{(mine / yahoo - 1) * 100:+.1f}" if mine and yahoo else "-"
        print(f"    {key:20s} {mine!s:>18} {yahoo!s:>18} {diff}")
    prices = y.history(period="max", auto_adjust=True)[["Open", "High", "Low", "Close", "Volume"]]
    raw_px = y.history(period="max", auto_adjust=False)["Close"]
    prices.columns = ["open", "high", "low", "close", "volume"]
    prices["raw_close"] = raw_px.reindex(prices.index)
    prices.index = prices.index.tz_localize(None)
    out = pit.on_bars(recs, prices)
    for day in ("2012-06-29", "2018-06-29", "2024-06-28"):
        row = out.loc[:day].iloc[-1]
        print(f"  {day}: fk={row['fin_fk']:.1f} pddd={row['fin_pddd']:.1f} roe={row['fin_roe']:.1f} "
              f"piotroski={row.get('fin_piotroski', float('nan'))} altman_z={row.get('fin_altman_z', float('nan')):.2f}")
