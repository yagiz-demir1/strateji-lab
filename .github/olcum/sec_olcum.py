"""Geçici: SEC companyfacts gerçek veride kayıtlar (PR'dan önce silinir)."""
import pandas as pd
from vela.data import sec_edgar, sec_financials as sec
from vela.data import fundamentals_pit as pit
sec_edgar.user_agent = lambda: "Vela research app github.com/yagiz-demir1/vela"
for t in ["AAPL", "MSFT", "JPM", "KO", "NVDA"]:
    try:
        data = sec.source(t)
    except Exception as e:
        print(t, "HATA", e); continue
    recs = data["records"]; q = [r for r in recs if r["kind"] == "Q"]; a = [r for r in recs if r["kind"] == "A"]
    full_q = [r for r in q if r["values"]["revenue"] is not None and r["values"]["net_income"] is not None]
    print(t, "çeyrek", len(q), "tam", len(full_q), "yıl", len(a), "ilk", q[0]["end"] if q else None, "son", q[-1]["end"] if q else None)
    for r in q[-6:]:
        v = r["values"]
        print("   ", r["end"], "avail", r["available"], "rev", v["revenue"], "ni", v["net_income"], "eq", v["equity"], "sh", v["shares"], "ebitda", v["ebitda"], "debt", v["total_debt"])
    st = pit.state_at(recs, pd.Timestamp.today().date())
    print("   TTM", st["flow_end"], st["flows"], "bal", st["balance"])
