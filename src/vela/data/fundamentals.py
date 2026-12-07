"""Finansal tablo verisi ve temel oranlar (G-077).

Şirketlerin gelir tablosu, bilanço ve nakit akışı tablolarını Yahoo Finance
üzerinden çeker, yerelleştirir ve önbelleğe alır.

BIST hisseleri (08.12): Yahoo'da BIST tabloları eksik ya da eski (ör. THYAO'da son kayıt 2022). Bu yüzden `.IS`
sembollerinde tablolar İş Yatırım'ın mali tablo verisinden okunur (`_isyatirim_source`; anahtar istemez, KAP'a
gönderilen tabloların aynısı, TL). Okunamazsa Yahoo'ya düşülür. Sonuçta `source` alanı kaynağı yazar.
"""

import json
import math
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from vela.data.symbols import get_symbol
from vela.data.filenames import safe_stem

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

# ---------- İş Yatırım (BIST) ----------

ISYATIRIM_URL = "https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx/MaliTablo"
ISYATIRIM_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; vela/1.0)", "Accept": "application/json"}
# Tablo biçimleri: sanayi/hizmet (konsolide), banka ve sigorta (önce konsolide, yoksa solo).
ISYATIRIM_GROUPS = ("XI_29", "UFRS_K", "UFRS")
# İş Yatırım her istekte tam 4 dönem ister (daha az dönemli istek boş döner): yıllıkta 2 × 4 yıl, çeyreklikte 3 × 4.
ANNUAL_YEARS = 8  # henüz açıklanmamış yıl boş gelir; ekranda en çok 5
QUARTER_YEARS = 3  # çeyreklikte 3 yıl × 4 çeyrek (ilk çeyreklerin farkı için önceki çeyrek de gerekir)

# Kalem → İş Yatırım kalem kodlarının toplamı. Kod listesi yerine fonksiyon: başka kalemlerden hesaplanır.
# Sanayi (XI_29): kodlar ve İngilizce adları 08.12.2026'da THYAO tablosundan.
ISYATIRIM_ITEMS: dict[str, dict[str, Any]] = {
    "sanayi": {
        "revenue": ["3C"],  # Net Sales
        "gross_profit": ["3D"],  # GROSS PROFIT (LOSS)
        # FAVÖK = brüt kâr − pazarlama − genel yönetim − Ar-Ge giderleri + amortisman (diğer faaliyet gelir/giderleri hariç)
        "ebitda": ["3D", "3DA", "3DB", "3DC", "4B"],
        "operating_income": ["3DF"],  # OPERATING PROFITS (esas faaliyet kârı)
        "net_income": ["3Z"],  # Parent Shares (ana ortaklık payı)
        "total_assets": ["1BL"],
        "total_liabilities": ["2A", "2B"],  # kısa + uzun vadeli yükümlülükler
        "equity": ["2O"],  # ana ortaklığa ait özkaynaklar
        "cash": ["1AA"],
        "total_debt": ["2AA", "2AAG", "2BA", "2BB"],  # kısa ve uzun vadeli finansal borçlar
        "operating_cash_flow": ["4C"],
        "capex": ["4CAI"],
        "free_cash_flow": ["4CB"],
        "shares": ["2OA"],  # ödenmiş sermaye (TL); BIST'te pay başına nominal 1 TL → pay sayısı
    },
    "banka": {  # UFRS banka biçimi (GARAN, ISCTR)
        "revenue": ["3CE"],  # toplam faaliyet gelirleri
        "operating_income": ["3CH"],  # net faaliyet kârı
        "net_income": ["3Z"],
        "total_assets": ["1Z"],
        "total_liabilities": lambda v: _diff(v.get("1Z"), v.get("2O")),  # pasif toplamı − özkaynak
        "equity": ["2O"],
        "cash": ["1A"],  # nakit değerler ve merkez bankası
        "total_debt": ["2C", "2D", "2E", "2NBA"],  # alınan krediler, para piyasaları, ihraç edilen menkul, sermaye benzeri
        "shares": ["2OA"],
    },
    "sigorta": {  # UFRS sigorta biçimi (AKGRT)
        "revenue": ["3A", "3D", "3FA"],  # hayat dışı, hayat ve emeklilik teknik gelirleri
        "operating_income": ["3K"],  # genel teknik bölüm dengesi
        "net_income": ["3Z"],
        "total_assets": ["1Z"],
        "total_liabilities": ["2I", "2MDZ"],
        "equity": ["2O"],
        "cash": ["1A"],
        "total_debt": ["2A", "2J"],  # finansal borçlar
    },
}
# Akım kalemleri: İş Yatırım çeyrek verisi yıl başından birikimlidir; çeyreklikte bir önceki çeyrekle farkı alınır.
FLOW_KEYS = {"revenue", "gross_profit", "ebitda", "operating_income", "net_income", "operating_cash_flow", "capex",
             "free_cash_flow"}
YAHOO_NAMES = {key: (yahoo if isinstance(yahoo, str) else yahoo[-1])
               for items in ITEMS.values() for key, _, yahoo in items}  # eps → "Basic EPS"
TABLE_OF = {key: table for table, items in ITEMS.items() for key, _, _ in items}


def _diff(a: float | None, b: float | None) -> float | None:
    return a - b if a is not None and b is not None else None


def _isyatirim_number(text: Any) -> float | None:
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) else number


def _isyatirim_fetch(params: dict[str, Any]) -> dict[str, Any]:
    url = ISYATIRIM_URL + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers=ISYATIRIM_HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 (sabit https adres)
        return json.loads(response.read().decode("utf-8-sig"))


def _isyatirim_format(codes: set[str]) -> str:
    if "1BL" in codes:
        return "sanayi"
    if "3CE" in codes:
        return "banka"
    if "3K" in codes:
        return "sigorta"
    raise ValueError("İş Yatırım: tablo biçimi tanınmadı.")


def isyatirim_tables(
    company: str,
    fetch: Callable[[dict[str, Any]], dict[str, Any]] = _isyatirim_fetch,
    today: date | None = None,
) -> dict[str, Any]:
    """İş Yatırım mali tabloları → `_yfinance_source` biçiminde tablolar (satırlar Yahoo adlarıyla, sütunlar dönem sonu).

    Her istek en çok 4 dönem alır. Çeyrek akım kalemleri birikimden çeyreğe çevrilir (Ç2 = 6 ay − 3 ay); önceki
    çeyrek yoksa boş kalır. Hisse başı kâr = net kâr / ödenmiş sermaye (pay başı nominal 1 TL).
    Şirket hiçbir biçimde bulunamazsa `LookupError`.
    """
    today = today or date.today()
    annual = [(year, 12) for year in range(today.year - ANNUAL_YEARS + 1, today.year + 1)]
    quarterly = [(year, month) for year in range(today.year - QUARTER_YEARS + 1, today.year + 1)
                 for month in (3, 6, 9, 12)]

    def request(group: str, periods: list[tuple[int, int]]) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"companyCode": company, "exchange": "TRY", "financialGroup": group}
        for i, (year, month) in enumerate(periods, start=1):
            params[f"year{i}"], params[f"period{i}"] = year, month
        answer = fetch(params)
        if not isinstance(answer, dict) or answer.get("ok") is False:
            raise ValueError(f"İş Yatırım: cevap beklenen biçimde değil ({company}).")
        return answer.get("value") or []

    def collect(group: str, periods: list[tuple[int, int]], first: list[dict] | None = None) -> dict:
        values: dict[tuple[int, int], dict[str, float]] = {p: {} for p in periods}
        for start in range(0, len(periods), 4):
            chunk = periods[start:start + 4]
            rows = first if start == 0 and first is not None else request(group, chunk)
            for row in rows:
                for i, p in enumerate(chunk, start=1):
                    number = _isyatirim_number(row.get(f"value{i}"))
                    if number is not None:
                        values[p][str(row.get("itemCode"))] = number
        return values

    # Grup seçimi: en yeni yılı dolu olan grup (ör. AKGRT'de konsolide tablo 2023'te kalmış, solo güncel).
    # Eşitlikte sıradaki ilk grup (sanayi, sonra konsolide).
    latest = annual[-4:][::-1]  # bu yıl, geçen yıl, ...
    group = first_rows = None
    best = len(latest)
    for candidate in ISYATIRIM_GROUPS:
        rows = request(candidate, latest)
        filled = [i for i in range(len(latest))
                  if any(_isyatirim_number(row.get(f"value{i + 1}")) is not None for row in rows)]
        if filled and filled[0] < best:
            group, first_rows, best = candidate, rows, filled[0]
    if group is None:
        raise LookupError(f"İş Yatırım'da {company} için mali tablo yok.")
    style = _isyatirim_format({str(row.get("itemCode")) for row in first_rows})
    items = ISYATIRIM_ITEMS[style]

    def item_values(raw: dict[str, float]) -> dict[str, float | None]:
        out: dict[str, float | None] = {}
        for key, rule in items.items():
            if callable(rule):
                out[key] = rule(raw)
            else:
                found = [raw[code] for code in rule if code in raw]
                out[key] = sum(found) if found else None
        return out

    def frames(values: dict[tuple[int, int], dict[str, float]], quarterly_mode: bool) -> dict[str, pd.DataFrame]:
        per_period = {p: item_values(raw) for p, raw in values.items() if raw}
        if quarterly_mode:  # birikimli akımlar → çeyrek
            discrete = {}
            for (year, month), row in per_period.items():
                previous = per_period.get((year, month - 3)) if month > 3 else None
                fixed = dict(row)
                for key in FLOW_KEYS:
                    if month > 3:
                        fixed[key] = _diff(row.get(key), previous.get(key)) if previous else None
                discrete[(year, month)] = fixed
            per_period = discrete
        for row in per_period.values():
            shares = row.get("shares")
            row["eps"] = row["net_income"] / shares if row.get("net_income") is not None and shares else None
        tables: dict[str, dict[str, dict[pd.Timestamp, float | None]]] = {t: {} for t in ITEMS}
        for (year, month), row in sorted(per_period.items()):
            end = pd.Timestamp(year, month, 1) + pd.offsets.MonthEnd(0)
            for key, yahoo in YAHOO_NAMES.items():
                tables[TABLE_OF[key]].setdefault(yahoo, {})[end] = row.get(key)
        out = {}
        for table, rows in tables.items():
            frame = pd.DataFrame(rows).T if rows else pd.DataFrame()
            if not frame.empty:
                frame = frame.astype(float).dropna(axis=1, how="all")
            out[table] = frame
        return out

    annual_frames = frames(collect(group, latest, first_rows) | collect(group, annual[:-4]), False)
    quarter_frames = frames(collect(group, quarterly), True)
    return {
        "income_annual": annual_frames["income"], "balance_annual": annual_frames["balance"],
        "cashflow_annual": annual_frames["cashflow"], "income_quarterly": quarter_frames["income"],
        "balance_quarterly": quarter_frames["balance"], "cashflow_quarterly": quarter_frames["cashflow"],
        "info": {"financialCurrency": "TRY"}, "source": "İş Yatırım", "group": group,
    }


def _bist_source(symbol: str) -> dict[str, Any]:
    """BIST hissesi: tablolar İş Yatırım'dan, piyasa oranları (piyasa değeri, F/K, PD/DD) Yahoo'dan.
    İş Yatırım okunamazsa bütün veri Yahoo'dan gelir."""
    try:
        raw = isyatirim_tables(symbol.removesuffix(".IS"))
    except (OSError, ValueError, LookupError):
        return {**_yfinance_source(symbol), "source": "Yahoo"}
    try:
        import yfinance as yf
        info = yf.Ticker(symbol).info
        raw["info"] = {**(info if isinstance(info, dict) else {}), "financialCurrency": "TRY"}
    except Exception:  # oranlar gelmese de tablolar gösterilsin
        pass
    return raw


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
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            # 08.12 öncesi kayıtlarda kaynak yok: BIST için eski Yahoo tablosu bekletilmeden yenilenir.
            if datetime.now() - mtime < timedelta(days=max_age_days) and "source" in cached:
                return cached
        except (json.JSONDecodeError, OSError):
            pass

    # Veri çekme
    if source is not None:
        fetch = source
    else:
        fetch = _bist_source if symbol.upper().endswith(".IS") else _yfinance_source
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
        "source": raw.get("source", "Yahoo"),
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
