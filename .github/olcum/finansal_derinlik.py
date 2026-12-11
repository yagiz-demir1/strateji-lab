"""Geçici ölçüm: finansal geçmiş derinliği (Yahoo, İş Yatırım, SEC). PR'a girmez."""
import json, urllib.request
import pandas as pd
import yfinance as yf
from vela.data import fundamentals as fu

US = ["AAPL", "MSFT", "JPM", "KO"]
BIST = ["THYAO.IS", "GARAN.IS", "ASELS.IS", "BIMAS.IS", "AKGRT.IS"]
OTHER = ["BP.L", "7203.T", "SAP.DE"]

def cols(df):
    return 0 if df is None or df.empty else df.shape[1]

for s in US + BIST + OTHER:
    t = yf.Ticker(s)
    line = {"sym": s}
    try:
        line["y_inc_a"] = cols(t.income_stmt); line["y_inc_q"] = cols(t.quarterly_income_stmt)
        line["y_bal_q"] = cols(t.quarterly_balance_sheet)
    except Exception as e: line["y_err"] = str(e)[:80]
    try:
        ed = t.get_earnings_dates(limit=100)
        rep = ed.dropna(subset=["Reported EPS"]) if ed is not None else None
        line["earn_dates"] = 0 if rep is None else len(rep)
        line["earn_first"] = None if rep is None or rep.empty else str(rep.index.min().date())
    except Exception as e: line["earn_err"] = str(e)[:80]
    try:
        sh = t.get_shares_full(start="2000-01-01")
        line["shares_first"] = None if sh is None or sh.empty else str(sh.index.min().date())
    except Exception as e: line["sh_err"] = str(e)[:80]
    try:  # yfinance zaman serisi (daha uzun olabilir)
        ts = t.get_income_stmt(freq="quarterly", pretty=False)
        line["y_ts_q"] = cols(ts)
    except Exception as e: line["ts_err"] = str(e)[:80]
    print(json.dumps(line), flush=True)

fu.QUARTER_YEARS = 20
fu.ANNUAL_YEARS = 20
for s in BIST:
    try:
        tabs = fu.isyatirim_tables(s.removesuffix(".IS"))
        q = tabs["income_quarterly"]; b = tabs["balance_quarterly"]
        ni = q.loc["Net Income"].dropna() if "Net Income" in q.index else pd.Series(dtype=float)
        eq = b.loc["Stockholders Equity"].dropna() if "Stockholders Equity" in b.index else pd.Series(dtype=float)
        print(json.dumps({"isy": s, "group": tabs["group"], "q_ni": len(ni), "q_ni_first": str(ni.index.min().date()) if len(ni) else None,
                          "q_eq": len(eq), "a_cols": cols(tabs["income_annual"]),
                          "ni_2022q4_vs": {str(k.date()): v for k, v in ni.tail(14).items()}}), flush=True)
    except Exception as e:
        print(json.dumps({"isy": s, "err": str(e)[:120]}), flush=True)

try:
    r = urllib.request.Request("https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json", headers={"User-Agent": "vela-olcum"})
    with urllib.request.urlopen(r, timeout=30) as resp:
        print("SEC", resp.status, len(resp.read()))
except Exception as e:
    print("SEC err", str(e)[:120])
