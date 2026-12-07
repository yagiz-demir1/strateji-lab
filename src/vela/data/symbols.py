"""Sembol listesi ve özellikleri (G-062).

Piyasadaki sembollerin (hisse, endeks, emtia) isimlerini, gruplarını,
borsalarını, para birimlerini ve dahil oldukları endeksleri yönetir.
"""

import os
from pathlib import Path
import pandas as pd

# src/vela/data/symbols.py → depo kökü üç klasör yukarıda.
_REPO_SYMBOLS_FILE = Path(__file__).resolve().parents[3] / "veri" / "semboller.csv"


def load_symbols(path: str | Path | None = None) -> pd.DataFrame:
    """Sembol dosyasını okur ve doğrular.

    path verilmezse VELA_SEMBOL_DOSYASI ortam değişkeni, o da yoksa depo kökündeki
    veri/semboller.csv dosyası kullanılır. Boş hücreler boş metin olarak okunur.
    indices sütunu ';' karakterine göre bölünmüş listeler içerir.
    """
    if path is None:
        path = os.environ.get("VELA_SEMBOL_DOSYASI")

    if path is None:
        if _REPO_SYMBOLS_FILE.is_file():
            path = _REPO_SYMBOLS_FILE
        else:
            path = Path("veri") / "semboller.csv"

    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Sembol dosyası bulunamadı: {path}")

    # Boş hücreler NaN yerine boş metin olmalı; pandas 3'te dtype=str StringDtype verir,
    # bu yüzden object kullanılır (metin sütunları object kalır).
    df = pd.read_csv(path, dtype=object).fillna("")

    expected_columns = [
        "symbol", "name", "group", "exchange", "currency",
        "asset_class", "sector", "indices", "timezone"
    ]
    missing = set(expected_columns) - set(df.columns)
    if missing:
        raise ValueError(f"Eksik sütun: {', '.join(sorted(missing))}")

    df = df[expected_columns].copy()

    # Doğrulamalar
    if df["symbol"].duplicated().any():
        dup = df.loc[df["symbol"].duplicated(), "symbol"].iloc[0]
        raise ValueError(f"{dup} sembolü birden fazla kez yazılmış.")

    valid_currencies = {"TRY", "EUR", "USD", "GBP", "JPY"}  # GBP, JPY: 07.12 (FTSE 100, Nikkei 225)
    valid_classes = {"hisse", "endeks", "emtia", "doviz", "tahvil"}  # doviz: G-073; tahvil: getiri serileri (07.12)

    # Satır satır dolaşılmaz: liste 700 sembolü geçti (07.12) ve bu dosya her istekte okunuyor.
    bad_currency = df.loc[~df["currency"].isin(valid_currencies), "currency"]
    if not bad_currency.empty:
        raise ValueError(f"Geçersiz para birimi: {bad_currency.iloc[0]}")
    bad_class = df.loc[~df["asset_class"].isin(valid_classes), "asset_class"]
    if not bad_class.empty:
        raise ValueError(f"Geçersiz varlık sınıfı: {bad_class.iloc[0]}")

    # indices sütununu listeye çevir
    df["indices"] = df["indices"].apply(
        lambda x: [i.strip() for i in x.split(";") if i.strip()]
    )

    return df


def get_symbol(symbol: str, path: str | Path | None = None) -> dict:
    """Sembol detaylarını sözlük olarak döndürür. indices anahtarı listedir."""
    df = load_symbols(path)
    row = df[df["symbol"] == symbol]
    if row.empty:
        raise KeyError(f"Sembol bulunamadı: {symbol}")
    return row.iloc[0].to_dict()


def select_symbols(
    index: str | None = None,
    exchange: str | None = None,
    asset_class: str | None = None,
    group: str | None = None,
    path: str | Path | None = None
) -> list[str]:
    """Verilen süzgeçlere uyan sembollerin kodlarını dosyadaki sırayla döndürür."""
    df = load_symbols(path)
    mask = pd.Series(True, index=df.index)

    if index:
        mask &= df["indices"].apply(lambda x: index in x)
    if exchange:
        mask &= (df["exchange"] == exchange)
    if asset_class:
        mask &= (df["asset_class"] == asset_class)
    if group:
        mask &= (df["group"] == group)

    return df.loc[mask, "symbol"].tolist()
