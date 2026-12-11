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

from vela.data.symbols import get_symbol, load_symbols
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
        "current_assets": ["1A"],  # dönen varlıklar (G-371, ekranda yok; cari oran için)
        "current_liabilities": ["2A"],  # kısa vadeli yükümlülükler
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
SHARES_ROW = "Ordinary Shares Number"  # Yahoo bilançosundaki pay sayısı satırı
# Ekranda gösterilmeyen, sadece nokta-zamanlı oranlar için yazılan bilanço satırları (İş Yatırım anahtarı → Yahoo adı)
HIDDEN_BALANCE = {"shares": SHARES_ROW, "current_assets": "Current Assets",  # G-371
                  "current_liabilities": "Current Liabilities"}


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
    annual_years: int | None = None,
    quarter_years: int | None = None,
) -> dict[str, Any]:
    """İş Yatırım mali tabloları → `_yfinance_source` biçiminde tablolar (satırlar Yahoo adlarıyla, sütunlar dönem sonu).

    Her istek en çok 4 dönem alır. Çeyrek akım kalemleri birikimden çeyreğe çevrilir (Ç2 = 6 ay − 3 ay); önceki
    çeyrek yoksa boş kalır. Hisse başı kâr = net kâr / ödenmiş sermaye (pay başı nominal 1 TL).
    Şirket hiçbir biçimde bulunamazsa `LookupError`.
    """
    today = today or date.today()
    annual_years = annual_years or ANNUAL_YEARS  # nokta-zamanlı geçmiş (G-284) daha uzun ister
    quarter_years = quarter_years or QUARTER_YEARS
    annual = [(year, 12) for year in range(today.year - annual_years + 1, today.year + 1)]
    quarterly = [(year, month) for year in range(today.year - quarter_years + 1, today.year + 1)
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
            # Pay sayısı (ödenmiş sermaye) ve dönen kalemler ekranda gösterilmez; nokta-zamanlı oranlar için (G-284, G-371)
            for key, yahoo in HIDDEN_BALANCE.items():
                tables["balance"].setdefault(yahoo, {})[end] = row.get(key)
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


# ---------- Özet oranlar (G-203) ----------

GROWTH_KEYS = ("revenue", "net_income")


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) or math.isinf(number) else number


def _ratio(a: float | None, b: float | None) -> float | None:
    return a / b if a is not None and b not in (None, 0) else None


def _positive_ratio(a: float | None, b: float | None) -> float | None:
    """Payda eksiyse (zarar, eksi FAVÖK) kat anlamsız: boş."""
    return a / b if a is not None and b is not None and b > 0 else None


def _change(new: float | None, old: float | None) -> float | None:
    """Yüzde değişim; eski değer sıfır ya da eksiyse (zarardan çıkış) anlamsız: boş."""
    return new / old - 1 if new is not None and old is not None and old > 0 else None


def _quarter_index(ts: Any) -> int:
    ts = pd.Timestamp(ts)
    return ts.year * 4 + (ts.month - 1) // 3


def _latest_values(rows: dict[str, list], dates: list, period: str, columns: list[str]):
    """Oranların dayanağı: (akış kalemleri, bilanço kalemleri, dayanak). Yıllıkta son yıl; çeyreklikte son 4 çeyreğin
    toplamı ve son çeyreğin bilançosu. Art arda 4 çeyrek yoksa (ya da sütun yoksa) hepsi boş, dayanak None."""
    if not dates:
        return {}, {}, None
    if period == "annual":
        flows = {key: rows[key][-1] for key in FLOW_KEYS if key in rows}
        basis = {"kind": "annual", "from": columns[-1], "to": columns[-1]}
    else:
        last = [_quarter_index(d) for d in dates[-4:]]
        if len(last) < 4 or last != list(range(last[0], last[0] + 4)):
            return {}, {}, None
        flows = {}
        for key in FLOW_KEYS:
            values = rows.get(key, [None])[-4:]
            flows[key] = sum(values) if len(values) == 4 and all(v is not None for v in values) else None
        basis = {"kind": "ttm", "from": columns[-4], "to": columns[-1]}
    balances = {key: rows[key][-1] for table, items in ITEMS.items() if table == "balance" for key, _, _ in items}
    return flows, balances, basis


def _table_ratios(flows: dict, balances: dict, market_cap: float | None) -> dict[str, float | None]:
    revenue, ebitda = flows.get("revenue"), flows.get("ebitda")
    net_income = flows.get("net_income")
    equity, debt, cash = balances.get("equity"), balances.get("total_debt"), balances.get("cash")
    net_debt = debt - cash if debt is not None and cash is not None else None
    enterprise = market_cap + net_debt if market_cap is not None and net_debt is not None else None
    return {
        "gross_margin": _ratio(flows.get("gross_profit"), revenue),
        "ebitda_margin": _ratio(ebitda, revenue),
        "operating_margin": _ratio(flows.get("operating_income"), revenue),
        "net_margin": _ratio(net_income, revenue),
        "roe": _ratio(net_income, equity),
        "debt_to_equity": _ratio(debt, equity),
        "net_debt_to_ebitda": _positive_ratio(net_debt, ebitda),
        "ev_to_ebitda": _positive_ratio(enterprise, ebitda),
        "fcf_yield": _ratio(flows.get("free_cash_flow"), market_cap),
    }


def _growth_series(values: list, dates: list, period: str) -> list[float | None]:
    """Her sütunun bir yıl önceki dönemine göre değişimi (yıllıkta önceki yıl, çeyreklikte geçen yılın aynı çeyreği)."""
    if period == "annual":
        index = {pd.Timestamp(d).year: i for i, d in enumerate(dates)}
        previous = [index.get(pd.Timestamp(d).year - 1) for d in dates]
    else:
        index = {_quarter_index(d): i for i, d in enumerate(dates)}
        previous = [index.get(_quarter_index(d) - 4) for d in dates]
    return [None if j is None else _change(values[i], values[j]) for i, j in enumerate(previous)]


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
    max_age_days: int = 7,
    symbols_path: str | Path | None = None,
) -> dict[str, Any]:
    """Hissenin finansal tablolarını ve özet oranlarını döndürür.

    Hisse olmayan varlıklar için 'available: False' döner. Sonuçlar yerel
    dosya sisteminde önbelleğe alınır.
    """
    if period not in ("annual", "quarterly"):
        raise ValueError(f"Geçersiz dönem: {period}")

    info_dict = get_symbol(symbol, symbols_path)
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
            # G-203 öncesi kayıtlarda büyüme yok: yeni oranlar için yenilenir.
            if datetime.now() - mtime < timedelta(days=max_age_days) and "source" in cached and "growth" in cached:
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

    # Özet oranlar (G-203): piyasa oranları kaynaktan; diğerleri tablolardan. Yıllıkta son yıl, çeyreklikte son 4
    # çeyreğin toplamı (TTM; bilanço kalemleri son çeyrek). Dönem dayanağı `stats_basis`'te.
    info = raw.get("info", {})
    rows = {r["key"]: r["values"] for table_name in ITEMS for r in result[table_name]}
    flows, balances, basis = _latest_values(rows, all_dates, period, columns)
    stats = {
        "market_cap": _number(info.get("marketCap")),
        "pe": _number(info.get("trailingPE")),
        "pb": _number(info.get("priceToBook")),
        "dividend_yield": _number(info.get("trailingAnnualDividendYield")),
    }
    stats.update(_table_ratios(flows, balances, stats["market_cap"]))
    if stats["pe"] is None:
        stats["pe"] = _positive_ratio(stats["market_cap"], flows.get("net_income"))
    growth = {key: _growth_series(rows[key], all_dates, period) for key in GROWTH_KEYS}
    stats["revenue_growth"] = growth["revenue"][-1] if basis and growth["revenue"] else None
    stats["net_income_growth"] = growth["net_income"][-1] if basis and growth["net_income"] else None
    result["stats"] = stats
    result["stats_basis"] = basis
    result["growth"] = growth

    # Önbelleğe kaydet
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")

    return result


# ---------- Benzer şirketlerle karşılaştırma (G-204) ----------

# Karşılaştırma tablosundaki oranlar (sırası ekrandaki sütun sırası).
COMPARE_KEYS = ("market_cap", "pe", "pb", "ev_to_ebitda", "net_margin", "roe", "revenue_growth", "debt_to_equity")
PEER_LIMIT = 10  # sektör benzeri en çok; elle eklenenlerle birlikte en çok 15 şirket
EXTRA_LIMIT = 5
COMPARE_WORKERS = 4
# Pazar: sembol listesindeki grup; ABD'nin iki borsası tek pazar.
MARKET_OF_GROUP = {"nasdaq": "abd", "nyse": "abd"}


def peer_symbols(symbol: str, limit: int = PEER_LIMIT, symbols_path: str | Path | None = None) -> list[str]:
    """Aynı pazar ve sektördeki diğer hisseler (sembol listesindeki sırayla, en çok `limit`)."""
    table = load_symbols(symbols_path)
    row = get_symbol(symbol, symbols_path)
    if not row.get("sector"):
        return []
    market = MARKET_OF_GROUP.get(row["group"], row["group"])
    markets = table["group"].map(lambda g: MARKET_OF_GROUP.get(g, g))
    same = table[(markets == market) & (table["sector"] == row["sector"]) & (table["asset_class"] == "hisse")
                 & (table["symbol"] != symbol)]
    return same["symbol"].head(limit).tolist()


def median_stats(rows: list[dict]) -> dict[str, float | None]:
    """Her oranın ortancası; eksik değerler sayılmaz."""
    result = {}
    for key in COMPARE_KEYS:
        values = sorted(v for row in rows if (v := row["stats"].get(key)) is not None)
        if not values:
            result[key] = None
            continue
        middle = len(values) // 2
        result[key] = values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / 2
    return result


def compare_financials(
    symbol: str,
    period: str = "annual",
    extra: list[str] | None = None,
    source: Callable[[str], dict[str, Any]] | None = None,
    cache_dir: str | Path | None = None,
    symbols_path: str | Path | None = None,
) -> dict[str, Any]:
    """Şirketi aynı pazar ve sektördeki hisselerle (ve elle eklenenlerle) aynı oranlarda karşılaştırır.

    Satırlar: önce şirketin kendisi, sonra sektör benzerleri, sonra eklenenler. Okunamayan şirketler `failed`'da;
    ortanca şirketin kendisi hariç benzerlerden. Oranlar `get_financials`'ınkiyle aynı (aynı önbellek).
    """
    info = get_symbol(symbol, symbols_path)
    if info["asset_class"] != "hisse":
        return {"symbol": symbol, "available": False, "message": "Karşılaştırma sadece hisselerde var."}
    order = [symbol] + peer_symbols(symbol, symbols_path=symbols_path)
    for item in (extra or [])[:EXTRA_LIMIT]:
        if item not in order:
            order.append(item)

    def one(item: str) -> dict[str, Any]:
        try:
            row = get_symbol(item, symbols_path)
        except KeyError:
            return {"symbol": item, "error": "Bilinmeyen sembol"}
        if row["asset_class"] != "hisse":
            return {"symbol": item, "error": "Hisse değil"}
        try:
            data = get_financials(item, period=period, source=source, cache_dir=cache_dir, symbols_path=symbols_path)
        except Exception as exc:  # bir şirket okunamazsa diğerleri yine gösterilir
            return {"symbol": item, "error": str(exc) or type(exc).__name__}
        return {"symbol": item, "name": row["name"], "currency": data.get("currency"), "selected": item == symbol,
                "stats": {key: data["stats"].get(key) for key in COMPARE_KEYS},
                "stats_basis": data.get("stats_basis")}

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=COMPARE_WORKERS) as pool:
        results = list(pool.map(one, order))
    rows = [r for r in results if "error" not in r]
    failed = [{"symbol": r["symbol"], "message": r["error"]} for r in results if "error" in r]
    if "error" in results[0]:  # şirketin kendisi okunamadıysa hata: karşılaştırmanın anlamı yok
        raise LookupError(f"{symbol}: {results[0]['error']}")
    return {
        "symbol": symbol,
        "available": True,
        "sector": info.get("sector") or None,
        "period": period,
        "rows": rows,
        "failed": failed,
        "median": median_stats([r for r in rows if not r["selected"]]),
    }
