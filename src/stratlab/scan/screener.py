"""Bütün sembollerde koşul arama ve tarayıcı mantığı (G-068)."""

import pandas as pd
from stratlab.data.store import read_prices
from stratlab.indicators.formula import evaluate, parse_formula


def scan(symbols, condition, columns=None, asof=None, timeframe="1d", root=None) -> pd.DataFrame:
    """Seçilen sembollerde verilen koşulu ve ek sütunları hesaplar.

    Her sembol için depodan asof gününe kadar (dahil) veri okunur. Koşul son mumda doğruysa
    sembol sonuç tablosuna eklenir. Formülü veya verisi hatalı olanlar `attrs['errors']` içine kaydedilir.
    """
    results = []
    errors = {}

    # read_prices [start, end) aralığını okuduğu için asof dahil olması için +1 gün
    end_date = None
    if asof:
        end_date = (pd.Timestamp(asof) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")

    try:
        parsed_condition = parse_formula(condition)
        parsed_cols = {}
        if columns:
            for name, form_text in columns.items():
                parsed_cols[name] = parse_formula(form_text)
    except Exception as e:
        # Ana formüllerden biri bile ayrıştırılamazsa bütün tarama iptal olur.
        raise ValueError(f"Formül ayrıştırma hatası: {e}")

    for symbol in sorted(symbols):
        try:
            df = read_prices(symbol, end=end_date, timeframe=timeframe, root=root)
            if df.empty:
                errors[symbol] = "Veri bulunamadı"
                continue

            # Koşulu değerlendir
            cond_series = evaluate(parsed_condition, df)
            if cond_series.empty:
                errors[symbol] = "Hesaplama sonucu boş"
                continue

            # Son değer True (veya 0'dan farklı) ise koşula uyuyor demektir
            match = cond_series.iloc[-1]
            if not match:
                continue

            # Satır verilerini topla
            row = {
                "symbol": symbol,
                "date": df.index[-1].strftime("%Y-%m-%d"),
                "close": float(df["close"].iloc[-1])
            }

            # Ek sütunları hesapla
            for name, p_formula in parsed_cols.items():
                col_series = evaluate(p_formula, df)
                if col_series.empty:
                    row[name] = None
                else:
                    val = col_series.iloc[-1]
                    # Numpy tiplerini Python tiplerine çevir (JSON ve serileştirme uyumu için)
                    if hasattr(val, "item"):
                        val = val.item()
                    row[name] = val

            results.append(row)

        except Exception as e:
            errors[symbol] = str(e)

    res_df = pd.DataFrame(results)
    if res_df.empty:
        # Boş tabloda bile beklenen sütunlar olsun
        cols = ["symbol", "date", "close"] + list(parsed_cols.keys())
        res_df = pd.DataFrame(columns=cols)

    res_df.attrs["errors"] = errors
    return res_df.sort_values("symbol")
