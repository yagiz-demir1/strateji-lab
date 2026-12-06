"""Finansal tablo verisi ve temel oranlar (G-077).

Şirketlerin gelir tablosu, bilanço ve nakit akışı tablolarını Yahoo Finance
üzerinden çeker, yerelleştirir ve önbelleğe alır.
"""

import json
import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from stratlab.data.symbols import get_symbol
from stratlab.data.filenames import safe_stem

# Sabit kalem tanımları (kod -> (Türkçe başlık, Yahoo satır adı))
ITEMS = {
    "income": [
        ("revenue", "Hasılat", "Total Revenue"),
        ("gross_profit", "Brüt kâr", "Gross Profit"),
        ("ebitda", "FAVÖK", "EBITDA"),
        ("operating_income", "Esas faaliyet kârı", "Operating Income"),
        ("net_income", "Net kâr", "Net Income"),
        ("eps", "Hisse başı kâr", ["Diluted EPS", "Basic EPS"]),
    ],
    "balance": [
        ("total_assets", "Toplam varlıklar", "Total Assets"),
        ("total_liabilities", "Toplam yükümlülükler", "Total Liabilities Net Minority Interest"),
        ("equity", "Özkaynaklar", "Stockholders Equity"),
        ("cash", "Nakit ve benzerleri", "Cash And Cash Equivalents"),
        ("total_debt", "Toplam borç", "Total Debt"),
    ],
    "cashflow": [
        ("operating_cash_flow", "İşletme faaliyetlerinden nakit", "Operating Cash Flow"),
        ("capex", "Yatırım harcamaları", "Capital Expenditure"),
        ("free_cash_flow", "Serbest nakit akışı", "Free Cash Flow"),
    ],
}

def _yfinance_source(symbol: str) -> dict[str, Any]:
    """Varsayılan yfinance veri kaynağı."""
    import yfinance as yf
    ticker = yf.Ticker(symbol)
    return {
        "income_annual": ticker.income_stmt,
        "income_quarterly": ticker.quarterly_income_stmt,
        "balance_annual": ticker.balance_sheet,
        "balance_quarterly": ticker.quarterly_balance_sheet,
        "cashflow_annual": ticker.cashflow,
        "cashflow_quarterly": ticker.quarterly_cashflow,
        "info": ticker.info
    }

def _format_col(ts: Any, period: str) -> str:
    """Tarihi dönem etiketine çevirir."""
    ts = pd.Timestamp(ts)
    if period == "annual":
        return str(ts.year)
    q = (ts.month - 1) // 3 + 1
    return f"{ts.year} Ç{q}"

def get_financials(
    symbol: str,
    period: str = "annual",
    source: Callable[[str], dict[str, Any]] | None = None,
    cache_dir: str | Path | None = None,
    max_age_days: int = 7
) -> dict[str, Any]:
    """Hissenin finansal tablolarını ve özet oranlarını döndürür.

    Hisse olmayan varlıklar için 'available: False' döner. Sonuçlar yerel
    dosya sisteminde önbelleğe alınır.
    """
    if period not in ("annual", "quarterly"):
        raise ValueError(f"Geçersiz dönem: {period}")

    info_dict = get_symbol(symbol)
    if info_dict["asset_class"] != "hisse":
        class_name = info_dict["asset_class"].capitalize()
        msg = f"{class_name} için finansal tablo yok."
        return {
            "symbol": symbol,
            "available": False,
            "asset_class": info_dict["asset_class"],
            "message": msg
        }

    if cache_dir is None:
        cache_dir = Path(".cache/finansallar")
    else:
        cache_dir = Path(cache_dir)

    cache_path = cache_dir / f"{safe_stem(symbol)}_{period}.json"
    
    # Önbellek kontrolü
    if cache_path.is_file():
        try:
            mtime = datetime.fromtimestamp(cache_path.stat().st_mtime)
            if datetime.now() - mtime < timedelta(days=max_age_days):
                return json.loads(cache_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass

    # Veri çekme
    fetch = source if source is not None else _yfinance_source
    raw = fetch(symbol)
    if not isinstance(raw.get("info"), dict):  # Yahoo şirket bilgisini bazen boş (None) döndürüyor
        raw = {**raw, "info": {}}

    def get_df(key: str) -> pd.DataFrame:
        df = raw.get(f"{key}_{period}")
        if df is None or (isinstance(df, pd.DataFrame) and df.empty):
            return pd.DataFrame()
        # Sütunları tarihe çevir, sırala (eskiden yeniye) ve sınırla
        df.columns = pd.to_datetime(df.columns)
        df = df.sort_index(axis=1)
        limit = 5 if period == "annual" else 8
        return df.iloc[:, -limit:]

    dfs = {
        "income": get_df("income"),
        "balance": get_df("balance"),
        "cashflow": get_df("cashflow")
    }

    # Ortak sütun etiketleri
    all_dates = pd.DatetimeIndex([])
    for df in dfs.values():
        if not df.empty:
            all_dates = all_dates.union(df.columns)
    # Tablolar farklı yılları kapsayabilir (ör. bilanço bir yıl eski): birleşim de 5/8 sütunla sınırlı.
    all_dates = sorted(all_dates)[-(5 if period == "annual" else 8):]
    columns = [_format_col(d, period) for d in all_dates]

    def get_row_values(df: pd.DataFrame, yahoo_key: str | list[str]) -> list[float | None]:
        if df.empty:
            return [None] * len(all_dates)
        keys = [yahoo_key] if isinstance(yahoo_key, str) else yahoo_key
        row = None
        for k in keys:
            if k in df.index:
                row = df.loc[k]
                break
        
        if row is None:
            return [None] * len(all_dates)

        res = []
        for d in all_dates:
            if d in row.index:
                val = row[d]
                if val is None or (isinstance(val, float) and math.isnan(val)):
                    res.append(None)
                else:
                    res.append(float(val))
            else:
                res.append(None)
        return res

    result: dict[str, Any] = {
        "symbol": symbol,
        "available": True,
        "currency": raw.get("info", {}).get("financialCurrency", info_dict["currency"]),
        "period": period,
        "columns": columns,
        "income": [],
        "balance": [],
        "cashflow": [],
        "stats": {}
    }

    for table_name, items in ITEMS.items():
        for key, title, yahoo_key in items:
            result[table_name].append({
                "key": key,
                "title": title,
                "values": get_row_values(dfs[table_name], yahoo_key)
            })

    # Özet Oranlar (info'dan)
    info = raw.get("info", {})
    stats = {
        "market_cap": info.get("marketCap"),
        "pe": info.get("trailingPE"),
        "pb": info.get("priceToBook"),
        "dividend_yield": info.get("trailingAnnualDividendYield")
    }

    # Son yıllık sütundan hesaplananlar
    inc_rows = {r["key"]: r["values"] for r in result["income"]}
    bal_rows = {r["key"]: r["values" ] for r in result["balance"]}

    def get_latest(row_key: str, table_rows: dict) -> float | None:
        vals = table_rows.get(row_key, [])
        return vals[-1] if vals and vals[-1] is not None else None

    if period == "annual" and columns:
        net_inc = get_latest("net_income", inc_rows)
        rev = get_latest("revenue", inc_rows)
        eq = get_latest("equity", bal_rows)
        debt = get_latest("total_debt", bal_rows)

        stats["net_margin"] = net_inc / rev if net_inc is not None and rev else None
        stats["roe"] = net_inc / eq if net_inc is not None and eq else None
        stats["debt_to_equity"] = debt / eq if debt is not None and eq else None
    else:
        stats.update({"net_margin": None, "roe": None, "debt_to_equity": None})

    # Stats temizliği: NaN -> None
    for k, v in stats.items():
        if isinstance(v, float) and math.isnan(v):
            stats[k] = None
    result["stats"] = stats

    # Önbelleğe kaydet
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")

    return result
