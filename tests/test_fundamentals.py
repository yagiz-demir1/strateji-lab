"""G-077 testleri: finansal tablo verisi ve temel oranlar."""

import pandas as pd
import pytest
from stratlab.data import fundamentals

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
