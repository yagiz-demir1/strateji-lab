"""G-046: Varlık başına artımlı fiyat önbelleği testleri."""

import pandas as pd
import pytest
from stratlab.data.loader import load_prices


class CallCounterSource:
    def __init__(self, df: pd.DataFrame):
        self.df = df
        self.calls = []

    def __call__(self, ticker: str, start: str, end: str) -> pd.DataFrame:
        self.calls.append((start, end))
        s_ts = pd.Timestamp(start)
        e_ts = pd.Timestamp(end)
        return self.df.loc[(self.df.index >= s_ts) & (self.df.index < e_ts)]


@pytest.fixture
def py_sample_df():
    dates = pd.date_range("2024-01-01", "2024-04-01", freq="B")
    return pd.DataFrame({
        "open": [100.0] * len(dates),
        "high": [101.0] * len(dates),
        "low": [99.0] * len(dates),
        "close": [100.0] * len(dates),
        "volume": [1000] * len(dates),
    }, index=dates)


def test_incremental_cache_behavior(tmp_path, py_sample_df):
    cache_dir = tmp_path / "cache"
    source = CallCounterSource(py_sample_df)

    # 1. Çağrı: 2024-01-01 - 2024-03-01
    res1 = load_prices("TEST", "2024-01-01", "2024-03-01", source=source, cache_dir=str(cache_dir))
    assert len(source.calls) == 1
    assert len(res1) > 0

    # Aynı aralık tekrar: 0 kaynak çağrısı
    res2 = load_prices("TEST", "2024-01-01", "2024-03-01", source=source, cache_dir=str(cache_dir))
    assert len(source.calls) == 1

    # Daha geniş aralık: 2024-01-01 - 2024-04-01 (sadece eksik son kısım istenir)
    res3 = load_prices("TEST", "2024-01-01", "2024-04-01", source=source, cache_dir=str(cache_dir))
    assert len(source.calls) == 2

    # Alt aralık: 2024-02-01 - 2024-03-01 (0 ek çağrı)
    res4 = load_prices("TEST", "2024-02-01", "2024-03-01", source=source, cache_dir=str(cache_dir))
    assert len(source.calls) == 2
    assert not res4.empty
