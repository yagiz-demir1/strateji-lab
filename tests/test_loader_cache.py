"""Varlık başına artımlı fiyat önbelleği testleri (G-046)."""

import pandas as pd
import pytest

from stratlab.data.loader import load_prices


class CallCounterSource:
    """Çağrıları kaydeden sahte kaynak; yfinance gibi bitiş gününü dahil etmez."""

    def __init__(self, df: pd.DataFrame):
        self.df = df
        self.calls = []

    def __call__(self, ticker: str, start: str, end: str) -> pd.DataFrame:
        self.calls.append((start, end))
        return self.df.loc[(self.df.index >= pd.Timestamp(start)) & (self.df.index < pd.Timestamp(end))]


@pytest.fixture
def sample_df():
    """2024-01-01 – 2024-04-30 iş günleri; kapanış her gün 1 artar (tarihleri ayırt etmek için)."""
    dates = pd.bdate_range("2024-01-01", "2024-04-30")
    close = [100.0 + i for i in range(len(dates))]
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1000}, index=dates)


def _expected(df, start, end):
    """Kaynağın [start, end) aralığındaki günleri."""
    return df.loc[(df.index >= pd.Timestamp(start)) & (df.index < pd.Timestamp(end))]


def test_incremental_cache_behavior(tmp_path, sample_df):
    """Görevdeki sıra: 1 çağrı, 0 çağrı, sadece eksik son kısım için 1 çağrı, alt aralıkta 0 çağrı."""
    cache_dir = str(tmp_path / "cache")
    source = CallCounterSource(sample_df)

    res1 = load_prices("TEST", "2024-01-01", "2024-03-01", source=source, cache_dir=cache_dir)
    assert source.calls == [("2024-01-01", "2024-03-01")]
    assert list(res1.index) == list(_expected(sample_df, "2024-01-01", "2024-03-01").index)

    load_prices("TEST", "2024-01-01", "2024-03-01", source=source, cache_dir=cache_dir)
    assert len(source.calls) == 1

    res3 = load_prices("TEST", "2024-01-01", "2024-04-01", source=source, cache_dir=cache_dir)
    assert source.calls[1] == ("2024-03-01", "2024-04-01")
    assert list(res3["close"]) == list(_expected(sample_df, "2024-01-01", "2024-04-01")["close"])

    res4 = load_prices("TEST", "2024-02-01", "2024-03-01", source=source, cache_dir=cache_dir)
    assert len(source.calls) == 2
    assert list(res4.index) == list(_expected(sample_df, "2024-02-01", "2024-03-01").index)


def test_earlier_start_downloads_only_missing_head(tmp_path, sample_df):
    """Önbellekten önceki tarih istenince sadece eksik baş kısım indirilir."""
    cache_dir = str(tmp_path / "cache")
    source = CallCounterSource(sample_df)
    load_prices("TEST", "2024-02-01", "2024-03-01", source=source, cache_dir=cache_dir)
    res = load_prices("TEST", "2024-01-01", "2024-03-01", source=source, cache_dir=cache_dir)
    assert source.calls[1] == ("2024-01-01", "2024-02-01")
    assert list(res["close"]) == list(_expected(sample_df, "2024-01-01", "2024-03-01")["close"])


def test_weekend_end_date_does_not_trigger_download(tmp_path, sample_df):
    """Bitiş hafta sonuna denk gelse de aynı istek ikinci kez kaynağı çağırmaz (istenen aralık kaydedilir)."""
    cache_dir = str(tmp_path / "cache")
    source = CallCounterSource(sample_df)
    load_prices("TEST", "2024-01-01", "2024-03-03", source=source, cache_dir=cache_dir)  # 3 Mart Pazar
    load_prices("TEST", "2024-01-01", "2024-03-03", source=source, cache_dir=cache_dir)
    assert len(source.calls) == 1


def test_one_file_per_ticker(tmp_path, sample_df):
    """Farklı tarih aralıkları aynı varlık için tek önbellek dosyası kullanır."""
    cache_dir = tmp_path / "cache"
    source = CallCounterSource(sample_df)
    load_prices("TEST", "2024-01-01", "2024-02-01", source=source, cache_dir=str(cache_dir))
    load_prices("TEST", "2024-01-01", "2024-04-01", source=source, cache_dir=str(cache_dir))
    assert sorted(p.name for p in cache_dir.iterdir()) == ["TEST.csv", "TEST.json"]


def test_cached_prices_equal_source_prices_exactly(tmp_path):
    """Önbellekten okunan fiyatlar kaynaktan ilk gelenlerle birebir aynıdır (son basamak dahil, G-049)."""
    import numpy as np

    dates = pd.bdate_range("2020-01-01", "2020-12-31")
    close = pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(1).normal(0, 0.01, len(dates)))), index=dates)

    def source(ticker, start, end):
        return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1000})

    first = load_prices("X", "2020-01-01", "2021-01-01", source=source, cache_dir=str(tmp_path))
    second = load_prices("X", "2020-01-01", "2021-01-01", source=source, cache_dir=str(tmp_path))
    assert (first["close"].to_numpy() == second["close"].to_numpy()).all()


def test_cache_file_is_read_once_per_process_and_reread_after_change(tmp_path, monkeypatch):
    """Aynı önbellek dosyası tekrar okunmaz; dosya değişince yeniden okunur; dönen veri kopyadır."""
    import numpy as np

    from stratlab.data import loader

    dates = pd.bdate_range("2020-01-01", "2021-12-31")
    close = pd.Series(np.linspace(100, 200, len(dates)), index=dates)

    def source(ticker, start, end):
        mask = (close.index >= pd.Timestamp(start)) & (close.index < pd.Timestamp(end))
        part = close[mask]
        return pd.DataFrame({"open": part, "high": part, "low": part, "close": part, "volume": 1000})

    reads = []
    real_read_csv = pd.read_csv
    monkeypatch.setattr(loader.pd, "read_csv", lambda *a, **k: reads.append(a[0]) or real_read_csv(*a, **k))

    load_prices("Y", "2020-01-01", "2021-01-01", source=source, cache_dir=str(tmp_path))  # kaynaktan, dosya yazılır
    first = load_prices("Y", "2020-01-01", "2021-01-01", source=source, cache_dir=str(tmp_path))
    first["close"] = -1.0  # dönen veriyi değiştirmek sonraki çağrıyı etkilemez
    second = load_prices("Y", "2020-01-01", "2021-01-01", source=source, cache_dir=str(tmp_path))
    assert len(reads) == 1
    assert (second["close"] > 0).all()

    extended = load_prices("Y", "2020-01-01", "2021-07-01", source=source, cache_dir=str(tmp_path))  # dosya büyür
    again = load_prices("Y", "2020-01-01", "2021-07-01", source=source, cache_dir=str(tmp_path))
    assert len(reads) == 2  # büyütme çağrısı bellekteki eski hâli kullandı; büyüyen dosya bir kez yeniden okundu
    assert again.index.max() == extended.index.max() >= pd.Timestamp("2021-06-30")
