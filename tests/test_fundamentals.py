"""G-077 testleri: finansal tablo verisi ve temel oranlar."""

import pandas as pd
import pytest
from vela.data import fundamentals

YEARS = ["2024-12-31", "2023-12-31", "2022-12-31", "2021-12-31", "2020-12-31", "2019-12-31"]

def table(rows, columns):
    return pd.DataFrame(rows, index=[pd.Timestamp(c) for c in columns]).T

class FakeSource:
    def __init__(self, **overrides):
        self.calls = 0
        self.data = {
            "income_annual": table({
                "Total Revenue": [100.0, 80.0, 60.0],
                "Net Income": [10.0, 8.0, 5.0],
                "Diluted EPS": [1.0, 0.8, 0.5]
            }, YEARS[:3]),
            "balance_annual": table({
                "Stockholders Equity": [50.0, 40.0, 30.0],
                "Total Debt": [20.0, 15.0, 10.0]
            }, YEARS[:3]),
            "cashflow_annual": table({"Free Cash Flow": [5.0, 4.0, 3.0]}, YEARS[:3]),
            "info": {"marketCap": 1000.0, "financialCurrency": "USD"}
        }
        self.data.update(overrides)

    def __call__(self, symbol):
        self.calls += 1
        return self.data

def test_get_financials_period_validation(tmp_path):
    with pytest.raises(ValueError, match="Geçersiz dönem"):
        fundamentals.get_financials("AAPL", period="aylik", cache_dir=tmp_path)

def test_get_financials_column_limits(tmp_path):
    # 6 yıllık veri veriyoruz, 5 sütun dönmeli
    income = table({"Total Revenue": [float(i) for i in range(6)]}, YEARS)
    source = FakeSource(income_annual=income)
    result = fundamentals.get_financials("AAPL", source=source, cache_dir=tmp_path)
    assert len(result["columns"]) == 5
    assert result["columns"] == ["2020", "2021", "2022", "2023", "2024"]

def test_get_financials_eps_fallback(tmp_path):
    # Diluted EPS yoksa Basic EPS kullanılmalı. 
    # Bütün tabloları tek güne sabitleyerek sütun uyumsuzluğunu engelliyoruz.
    dates = ["2024-12-31"]
    income = table({"Total Revenue": [10.0], "Basic EPS": [1.2]}, dates)
    balance = table({"Stockholders Equity": [5.0], "Total Debt": [2.0]}, dates)
    cashflow = table({"Free Cash Flow": [1.0]}, dates)
    source = FakeSource(income_annual=income, balance_annual=balance, cashflow_annual=cashflow)
    result = fundamentals.get_financials("AAPL", source=source, cache_dir=tmp_path)
    eps_row = next(r for r in result["income"] if r["key"] == "eps")
    assert eps_row["values"] == [1.2]

def test_get_financials_non_stock_assets(tmp_path):
    # Endeks için available False olmalı, kaynak çağrılmamalı
    def error_source(_):
        raise AssertionError("Çağrılmamalı")
    
    result = fundamentals.get_financials("XU100.IS", source=error_source, cache_dir=tmp_path)
    assert result["available"] is False
    assert "Endeks" in result["message"]

def test_get_financials_calculated_stats(tmp_path):
    # net_margin = 10 / 100 = 0.1
    # roe = 10 / 50 = 0.2
    # debt_to_equity = 20 / 50 = 0.4
    source = FakeSource()
    result = fundamentals.get_financials("AAPL", source=source, cache_dir=tmp_path)
    stats = result["stats"]
    assert stats["net_margin"] == pytest.approx(0.1)
    assert stats["roe"] == pytest.approx(0.2)
    assert stats["debt_to_equity"] == pytest.approx(0.4)

def test_get_financials_caching_and_expiration(tmp_path):
    source = FakeSource()
    # İlk çağrı
    fundamentals.get_financials("AAPL", source=source, cache_dir=tmp_path)
    assert source.calls == 1
    
    # İkinci çağrı (önbellekten)
    fundamentals.get_financials("AAPL", source=source, cache_dir=tmp_path)
    assert source.calls == 1
    
    # Süresi dolmuş çağrı
    fundamentals.get_financials("AAPL", source=source, cache_dir=tmp_path, max_age_days=0)
    assert source.calls == 2

def test_get_financials_missing_table_handling(tmp_path):
    source = FakeSource(income_annual=None)
    result = fundamentals.get_financials("AAPL", source=source, cache_dir=tmp_path)
    # Tablo kalemleri gelmeli ama değerler None olmalı
    income_rows = result["income"]
    assert len(income_rows) > 0
    assert all(v is None for r in income_rows for v in r["values"])

def test_get_financials_source_error(tmp_path):
    # Bilinen bir sembol kullanıp sadece kaynağın hata vermesini sağlıyoruz.
    def broken_source(_):
        raise ConnectionError("Kaynak hatası")
    with pytest.raises(ConnectionError):
        fundamentals.get_financials("THYAO.IS", source=broken_source, cache_dir=tmp_path)


def test_union_of_table_dates_is_still_limited_to_five_years(tmp_path):
    """Bilanço gelir tablosundan bir yıl eskiyse de en fazla 5 sütun (inceleme, 30.11)."""
    def table(years, rows):
        cols = pd.to_datetime([f"{y}-12-31" for y in years])
        return pd.DataFrame({c: [1.0] * len(rows) for c in cols}, index=rows)

    def source(symbol):
        return {"income_annual": table(range(2021, 2026), ["Total Revenue", "Net Income"]),
                "balance_annual": table(range(2020, 2025), ["Stockholders Equity"]),
                "cashflow_annual": table(range(2021, 2026), ["Free Cash Flow"]),
                "info": None}

    result = fundamentals.get_financials("AAPL", source=source, cache_dir=tmp_path)
    assert result["columns"] == ["2021", "2022", "2023", "2024", "2025"]
    assert result["currency"] == "USD"  # şirket bilgisi boşsa sembol listesindeki para birimi


# ---------- 08.12: BIST tabloları İş Yatırım'dan ----------

TODAY = __import__("datetime").date(2026, 12, 8)


def isyatirim_fake(data_by_group):
    """İş Yatırım cevabını taklit eder: {grup: {(yıl, ay): {kod: değer}}}. Açıklanmamış dönem null döner."""
    calls = []

    def fetch(params):
        calls.append(params)
        periods = data_by_group.get(params["financialGroup"], {})
        if not periods:
            return {"ok": True, "value": []}
        codes = sorted({code for values in periods.values() for code in values})
        rows = []
        for code in codes:
            row = {"itemCode": code, "itemDescTr": code, "itemDescEng": code}
            for i in range(1, 5):
                if f"year{i}" in params:
                    value = periods.get((params[f"year{i}"], params[f"period{i}"]), {}).get(code)
                    row[f"value{i}"] = None if value is None else str(value)
            rows.append(row)
        return {"ok": True, "value": rows}
    fetch.calls = calls
    return fetch


def industrial(scale):
    """Sanayi biçiminde bir dönem (değerler `scale` ile çarpılır). 1BL olduğu için biçim "sanayi" tanınır."""
    return {"3C": 100 * scale, "3D": 40 * scale, "3DA": -10 * scale, "3DB": -5 * scale, "3DC": 0, "4B": 3 * scale,
            "3DF": 22 * scale, "3Z": 12 * scale, "1BL": 500.0, "2A": 100.0, "2B": 150.0, "2O": 240.0, "1AA": 30.0,
            "2AA": 50.0, "2AAG": 1.0, "2BA": 90.0, "2BB": 0.0, "4C": 20 * scale, "4CAI": -8 * scale,
            "4CB": 12 * scale, "2OA": 4.0}


def test_isyatirim_industrial_annual_items():
    """Sanayi biçimi: FAVÖK, toplam yükümlülük, borç ve hisse başı kâr kodlardan hesaplanır; boş yıl atlanır."""
    fetch = isyatirim_fake({"XI_29": {(2023, 12): industrial(1), (2024, 12): industrial(2), (2025, 12): industrial(3)}})
    raw = fundamentals.isyatirim_tables("THYAO", fetch=fetch, today=TODAY)
    assert raw["group"] == "XI_29" and raw["source"] == "İş Yatırım"
    income = raw["income_annual"]
    assert [ts.year for ts in income.columns] == [2023, 2024, 2025]  # 2026 henüz açıklanmadı: sütun yok
    assert income.loc["Total Revenue"].tolist() == [100.0, 200.0, 300.0]
    assert income.loc["EBITDA"].iloc[-1] == (40 - 10 - 5 + 0 + 3) * 3  # brüt kâr − giderler + amortisman
    assert income.loc["Basic EPS"].iloc[-1] == 36 / 4  # net kâr / ödenmiş sermaye
    balance = raw["balance_annual"]
    assert balance.loc["Total Liabilities Net Minority Interest"].iloc[-1] == 250.0
    assert balance.loc["Total Debt"].iloc[-1] == 141.0
    assert raw["cashflow_annual"].loc["Capital Expenditure"].iloc[-1] == -24.0
    assert all(call["exchange"] == "TRY" for call in fetch.calls)


def test_isyatirim_quarters_are_made_discrete():
    """Çeyrek akımları yıl başından birikimli gelir: Ç1 aynen, Ç2 = 6 ay − 3 ay; bilanço kalemleri değişmez."""
    periods = {(2026, 3): industrial(1), (2026, 6): industrial(3), (2026, 9): industrial(6), (2025, 12): industrial(10)}
    raw = fundamentals.isyatirim_tables("THYAO", fetch=isyatirim_fake({"XI_29": periods}), today=TODAY)
    income = raw["income_quarterly"]
    revenue = {f"{ts.year}-{ts.month}": value for ts, value in income.loc["Total Revenue"].items()}
    assert revenue["2026-3"] == 100.0 and revenue["2026-6"] == 200.0 and revenue["2026-9"] == 300.0
    assert "2025-12" not in revenue  # 9 aylık 2025 yok: Ç4 akımları hesaplanamaz (sütun boş kalır)
    assert raw["balance_quarterly"].loc["Total Assets"].tolist() == [500.0] * 4


def test_isyatirim_bank_format_is_used_when_industrial_is_empty():
    bank = {"1Z": 1000.0, "2O": 120.0, "1A": 80.0, "3CE": 60.0, "3CH": 25.0, "3Z": 20.0, "2C": 10.0, "2D": 5.0,
            "2E": 7.0, "2NBA": 3.0, "2OA": 4.0}
    fetch = isyatirim_fake({"XI_29": {}, "UFRS_K": {(2025, 12): bank}})
    raw = fundamentals.isyatirim_tables("GARAN", fetch=fetch, today=TODAY)
    assert raw["group"] == "UFRS_K"
    assert raw["balance_annual"].loc["Total Liabilities Net Minority Interest"].iloc[-1] == 880.0
    assert raw["balance_annual"].loc["Total Debt"].iloc[-1] == 25.0
    assert raw["income_annual"].loc["Total Revenue"].iloc[-1] == 60.0


def test_isyatirim_unknown_company():
    with pytest.raises(LookupError):
        fundamentals.isyatirim_tables("YOKBOYLE", fetch=isyatirim_fake({}), today=TODAY)


def test_bist_financials_use_isyatirim_and_fall_back_to_yahoo(tmp_path, monkeypatch):
    """Kaynak verilmezse BIST hissesi İş Yatırım'dan gelir; İş Yatırım okunamazsa Yahoo'ya düşülür."""
    real = fundamentals.isyatirim_tables
    fetch = isyatirim_fake({"XI_29": {(2025, 12): industrial(1)}})
    monkeypatch.setattr(fundamentals, "isyatirim_tables", lambda company: real(company, fetch=fetch, today=TODAY))
    yahoo = FakeSource()
    monkeypatch.setattr(fundamentals, "_yfinance_source", yahoo)
    result = fundamentals.get_financials("THYAO.IS", cache_dir=tmp_path)
    assert result["source"] == "İş Yatırım" and result["currency"] == "TRY"
    assert result["columns"] == ["2025"]
    assert next(r for r in result["income"] if r["key"] == "revenue")["values"] == [100.0]
    assert yahoo.calls == 0  # piyasa oranları yfinance.Ticker ile alınır; tablolar Yahoo'dan alınmaz

    def broken(company):
        raise OSError("bağlantı yok")
    monkeypatch.setattr(fundamentals, "isyatirim_tables", broken)
    result = fundamentals.get_financials("GARAN.IS", cache_dir=tmp_path)
    assert result["source"] == "Yahoo" and yahoo.calls == 1
    us = fundamentals.get_financials("AAPL", cache_dir=tmp_path)  # BIST dışı hisse doğrudan Yahoo
    assert us["source"] == "Yahoo" and yahoo.calls == 2


def test_isyatirim_group_with_newest_year_wins():
    """AKGRT gibi: konsolide tablo 2023'te kalmış, solo tablo güncel → solo seçilir (08.12 gerçek veride görüldü)."""
    old = {"1Z": 100.0, "2O": 10.0, "3K": 1.0, "3Z": 1.0, "1A": 5.0}
    fetch = isyatirim_fake({"UFRS_K": {(2023, 12): old}, "UFRS": {(2023, 12): old, (2025, 12): {**old, "3Z": 7.0}}})
    raw = fundamentals.isyatirim_tables("AKGRT", fetch=fetch, today=TODAY)
    assert raw["group"] == "UFRS"
    assert raw["income_annual"].loc["Net Income"].iloc[-1] == 7.0


def test_isyatirim_requests_always_ask_four_periods():
    fetch = isyatirim_fake({"XI_29": {(2025, 12): industrial(1)}})
    fundamentals.isyatirim_tables("THYAO", fetch=fetch, today=TODAY)
    assert all("year4" in call and "period4" in call for call in fetch.calls)


def test_isyatirim_real_thyao_numbers():
    """08.12.2026'da İş Yatırım'dan okunan THYAO değerleri (TL). 2025 yıllık ve 2025 çeyrekleri."""
    annual = {(2025, 12): {"3C": 1187816196737, "3D": 193387862297, "3DA": -88577260070, "3DB": -25825658597,
                           "3DC": 0, "4B": 117706027115, "3DF": 112045864239, "3Z": 146952895515,
                           "1BL": 2482297808574, "2A": 549576578894, "2B": 799873133479, "2O": 1132805828348,
                           "2OA": 1380000000, "2AA": 201935914117, "2AAG": 1243172, "2BA": 748162144021, "2BB": 0}}
    quarters = {(2025, 3): {"3C": 176712000000, "3Z": -1818000000, "1BL": 1534946000000, "2OA": 1380000000},
                (2025, 6): {"3C": 408036000000, "3Z": 25013000000, "1BL": 1652589000000, "2OA": 1380000000}}
    raw = fundamentals.isyatirim_tables("THYAO", fetch=isyatirim_fake({"XI_29": {**annual, **quarters}}), today=TODAY)
    income = raw["income_annual"]
    assert income.loc["Total Revenue", pd.Timestamp("2025-12-31")] == 1187816196737
    # FAVÖK: 193.39 − 88.58 − 25.83 + 117.71 = 196.69 milyar TL
    assert round(income.loc["EBITDA", pd.Timestamp("2025-12-31")] / 1e9, 2) == 196.69
    assert round(income.loc["Basic EPS", pd.Timestamp("2025-12-31")], 2) == 106.49  # 146.95 milyar / 1.38 milyar pay
    balance = raw["balance_annual"]
    assert round(balance.loc["Total Debt", pd.Timestamp("2025-12-31")] / 1e9, 1) == 950.1
    q = raw["income_quarterly"]
    assert q.loc["Total Revenue", pd.Timestamp("2025-06-30")] == 408036000000 - 176712000000  # Ç2 = 6 ay − 3 ay
    assert q.loc["Net Income", pd.Timestamp("2025-06-30")] == 25013000000 + 1818000000


def test_cache_from_before_source_field_is_refreshed(tmp_path):
    """08.12 öncesi önbellek (kaynak alanı yok, BIST için eski Yahoo tablosu) beklemeden yenilenir."""
    (tmp_path / "AAPL_annual.json").write_text('{"symbol": "AAPL", "columns": ["2022"]}', encoding="utf-8")
    source = FakeSource()
    result = fundamentals.get_financials("AAPL", source=source, cache_dir=tmp_path)
    assert source.calls == 1 and result["source"] == "Yahoo"
    fundamentals.get_financials("AAPL", source=source, cache_dir=tmp_path)
    assert source.calls == 1  # yeni kayıt önbellekten
