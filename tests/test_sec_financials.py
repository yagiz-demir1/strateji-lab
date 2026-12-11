"""SEC companyfacts → nokta-zamanlı dönem kayıtları (G-286). SEC'e gidilmez: sahte cevap."""

import json

import pandas as pd
import pytest

from vela.data import fundamentals_pit as pit
from vela.data import sec_financials as sec


def fact(start, end, val, filed, form="10-Q"):
    row = {"end": end, "val": val, "filed": filed, "form": form}
    if start:
        row["start"] = start
    return row


def company():
    usd = lambda rows: {"units": {"USD": rows}}  # noqa: E731
    return {"facts": {
        "us-gaap": {
            "Revenues": usd([
                fact("2023-01-01", "2023-03-31", 100, "2023-05-01"),
                fact("2023-04-01", "2023-06-30", 120, "2023-08-01"),
                fact("2023-01-01", "2023-06-30", 220, "2023-08-01"),
                fact("2023-01-01", "2023-09-30", 360, "2023-11-01"),
                fact("2023-01-01", "2023-12-31", 500, "2024-02-01", "10-K"),
                fact("2023-01-01", "2023-03-31", 105, "2024-05-01"),  # sonraki raporda karşılaştırma (düzeltilmiş)
            ]),
            "RevenueFromContractWithCustomerExcludingAssessedTax": usd([  # şirket etiket değiştirdi
                fact("2024-01-01", "2024-03-31", 130, "2024-05-01"),
            ]),
            "NetIncomeLoss": usd([
                fact("2023-01-01", "2023-03-31", 10, "2023-05-01"),
                fact("2023-01-01", "2023-06-30", 25, "2023-08-01"),
                fact("2023-01-01", "2023-09-30", 45, "2023-11-01"),
                fact("2023-01-01", "2023-12-31", 70, "2024-02-01", "10-K"),
                fact("2024-01-01", "2024-03-31", 30, "2024-05-01"),
            ]),
            "OperatingIncomeLoss": usd([fact("2023-01-01", "2023-03-31", 15, "2023-05-01")]),
            "DepreciationDepletionAndAmortization": usd([fact("2023-01-01", "2023-03-31", 5, "2023-05-01")]),
            "StockholdersEquity": usd([fact(None, "2023-03-31", 400, "2023-05-01"),
                                       fact(None, "2023-06-30", 410, "2023-08-01")]),
            "LongTermDebtNoncurrent": usd([fact(None, "2023-03-31", 50, "2023-05-01")]),
            "LongTermDebtCurrent": usd([fact(None, "2023-03-31", 10, "2023-05-01")]),
            "CommonStockSharesOutstanding": {"units": {"shares": [fact(None, "2023-03-31", 1000, "2023-05-01")]}},
        },
        "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
            fact(None, "2023-07-20", 990, "2023-08-01")]}}},
    }}


def by_end(records, kind="Q"):
    return {r["end"]: r for r in records if r["kind"] == kind}


def test_quarters_direct_and_from_cumulative():
    quarters = by_end(sec.records(company()))
    assert quarters["2023-03-31"]["values"]["revenue"] == 100  # ilk başvurulan rakam (105 değil)
    assert quarters["2023-06-30"]["values"]["revenue"] == 120  # doğrudan 3 aylık
    assert quarters["2023-09-30"]["values"]["revenue"] == 140  # 9 ay − 6 ay
    assert quarters["2023-12-31"]["values"]["revenue"] == 140  # yıl − 9 ay
    assert [quarters[e]["values"]["net_income"] for e in ("2023-03-31", "2023-06-30", "2023-09-30", "2023-12-31")] \
        == [10, 15, 20, 25]


def test_tag_change_is_followed():
    assert by_end(sec.records(company()))["2024-03-31"]["values"]["revenue"] == 130


def test_available_is_day_after_latest_first_filing():
    quarters = by_end(sec.records(company()))
    assert quarters["2023-03-31"]["available"] == "2023-05-02"
    assert quarters["2023-12-31"]["available"] == "2024-02-02"  # 10-K ile
    assert quarters["2023-03-31"]["basis"] == "sec_basvuru"


def test_balance_items_ebitda_debt_and_shares():
    quarters = by_end(sec.records(company()))
    q1 = quarters["2023-03-31"]["values"]
    assert q1["equity"] == 400 and q1["total_debt"] == 60 and q1["ebitda"] == 20 and q1["shares"] == 1000
    q2 = quarters["2023-06-30"]["values"]
    assert q2["shares"] == 990  # kapak sayfası sayımı
    assert q2["total_debt"] is None and q2["ebitda"] is None


def test_annual_record():
    annual = by_end(sec.records(company()), "A")
    assert annual["2023-12-31"]["values"]["revenue"] == 500 and annual["2023-12-31"]["available"] == "2024-02-02"


def test_records_feed_daily_ratios_without_lookahead():
    records = sec.records(company())
    index = pd.bdate_range("2023-01-02", "2024-06-28")
    close = pd.Series(1.0, index=index)
    prices = pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0,
                           "raw_close": close})
    out = pit.on_bars(records, prices)
    # 2024-02-02: 4 çeyrek (100+120+140+140 = 500 hasılat, 70 kâr) biliniyor; bir gün önce bilinmiyor
    assert out.loc[pd.Timestamp("2024-02-01"), "fin_net_marj"] != pytest.approx(14.0)
    assert out.loc[pd.Timestamp("2024-02-02"), "fin_net_marj"] == pytest.approx(14.0)


def test_source_uses_cik_and_reports_sec(monkeypatch):
    monkeypatch.setattr(sec, "_CIK", {})
    asked = []

    def get(url):
        asked.append(url)
        if url == sec.sec_edgar.TICKERS_URL:
            return json.dumps({"0": {"ticker": "AAPL", "cik_str": 320193}})
        return json.dumps(company())

    data = sec.source("AAPL", get)
    assert data["source"] == "SEC" and data["records"]
    assert asked[-1].endswith("CIK0000320193.json")
    with pytest.raises(LookupError):
        sec.cik_of("YOKBOYLE", get)


def test_available_needs_contact(monkeypatch, tmp_path):
    monkeypatch.delenv("VELA_SEC_KULLANICI", raising=False)
    monkeypatch.setenv("VELA_ANAHTAR_DOSYASI", str(tmp_path / "yok.env"))
    assert not sec.available()
    keys = tmp_path / "anahtarlar.env"
    keys.write_text("VELA_SEC_KULLANICI=Vela arastirma vela@example.com\n", encoding="utf-8")
    monkeypatch.setenv("VELA_ANAHTAR_DOSYASI", str(keys))
    assert sec.available()  # anahtarlar.env'den de okunur


def test_load_uses_sec_records_and_marks_full(tmp_path, monkeypatch):
    monkeypatch.setenv("VELA_SEC_KULLANICI", "Vela arastirma vela@example.com")

    def source(symbol, first):
        return {"records": sec.records(company()), "source": "SEC", "info": {}}, []

    data = pit.load("AAPL", cache_dir=tmp_path, source=source)
    assert data["full"] and data["source"] == "SEC" and len(data["records"]) >= 5


def test_items_for_extra_ratios_and_scores():
    """G-371/G-372 kalemleri: brüt kâr (yoksa satış − satış maliyeti), işletme nakdi, serbest nakit, bilanço."""
    data = company()
    gaap = data["facts"]["us-gaap"]
    usd = lambda rows: {"units": {"USD": rows}}  # noqa: E731
    gaap["CostOfRevenue"] = usd([fact("2023-01-01", "2023-03-31", 60, "2023-05-01")])
    gaap["GrossProfit"] = usd([fact("2023-04-01", "2023-06-30", 50, "2023-08-01")])
    gaap["NetCashProvidedByUsedInOperatingActivities"] = usd([
        fact("2023-01-01", "2023-03-31", 12, "2023-05-01"), fact("2023-01-01", "2023-06-30", 30, "2023-08-01")])
    gaap["PaymentsToAcquirePropertyPlantAndEquipment"] = usd([
        fact("2023-01-01", "2023-03-31", 4, "2023-05-01"), fact("2023-01-01", "2023-06-30", 9, "2023-08-01")])
    for tag, value in (("Assets", 900), ("AssetsCurrent", 300), ("LiabilitiesCurrent", 150), ("Liabilities", 500),
                       ("RetainedEarningsAccumulatedDeficit", 200)):
        gaap[tag] = usd([fact(None, "2023-03-31", value, "2023-05-01")])
    quarters = by_end(sec.records(data))
    q1, q2 = quarters["2023-03-31"]["values"], quarters["2023-06-30"]["values"]
    assert q1["gross_profit"] == 40 and q2["gross_profit"] == 50  # 100 − 60; doğrudan
    assert (q1["operating_cash_flow"], q1["free_cash_flow"]) == (12, 8)
    assert (q2["operating_cash_flow"], q2["free_cash_flow"]) == (18, 13)  # birikimliden: 30−12, (30−9)−(12−4)
    assert (q1["total_assets"], q1["current_assets"], q1["current_liabilities"], q1["total_liabilities"],
            q1["retained_earnings"], q1["operating_income"]) == (900, 300, 150, 500, 200, 15)


def test_debt_tag_groups_and_liabilities_fallback():
    """11.12 gerçek veri: KO uzun vadeli borcu başka etiketle veriyor; çoğu şirkette "Liabilities" yok."""
    data = company()
    gaap = data["facts"]["us-gaap"]
    usd = lambda rows: {"units": {"USD": rows}}  # noqa: E731
    del gaap["LongTermDebtNoncurrent"], gaap["LongTermDebtCurrent"]
    gaap["LongTermDebtAndCapitalLeaseObligations"] = usd([fact(None, "2023-03-31", 40, "2023-05-01")])
    gaap["LongTermDebtAndCapitalLeaseObligationsCurrent"] = usd([fact(None, "2023-03-31", 5, "2023-05-01")])
    gaap["CommercialPaper"] = usd([fact(None, "2023-03-31", 3, "2023-05-01")])
    gaap["LiabilitiesAndStockholdersEquity"] = usd([fact(None, "2023-03-31", 1000, "2023-05-01")])
    gaap["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"] = usd(
        [fact(None, "2023-03-31", 420, "2023-05-01")])
    q1 = by_end(sec.records(data))["2023-03-31"]["values"]
    assert q1["total_debt"] == 48 and q1["total_liabilities"] == 580
    gaap["LongTermDebt"] = usd([fact(None, "2023-03-31", 44, "2023-05-01")])  # toplam etiket varsa o (çift sayım yok)
    assert by_end(sec.records(data))["2023-03-31"]["values"]["total_debt"] == 47


def test_tables_for_financials_tab():
    """G-287: kayıtlar → sekme tabloları (Yahoo satır adları, bütün dönemler)."""
    raw = sec.tables("AAPL", get=lambda url: json.dumps(company() if "companyfacts" in url else {
        "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple"}}))
    assert raw["source"] == "SEC"
    income = raw["income_quarterly"]
    assert income.loc["Total Revenue", pd.Timestamp("2023-06-30")] == 120
    assert income.loc["Diluted EPS", pd.Timestamp("2023-03-31")] == pytest.approx(10 / 1000)
    assert raw["balance_quarterly"].loc["Stockholders Equity", pd.Timestamp("2023-03-31")] == 400
    assert raw["income_annual"].loc["Total Revenue", pd.Timestamp("2023-12-31")] == 500
