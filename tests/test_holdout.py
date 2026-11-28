'''Ayrılmış dönem (holdout) testleri (G-030).'''

import pandas as pd
import pytest

from stratlab.validation.holdout import split_holdout
from stratlab.batch import run_batch


def test_split_holdout_basic():
    '''split_holdout fonksiyonu geliştirme ve final olarak doğru bölme yapmalıdır.'''
    dates = pd.bdate_range('2015-01-01', '2024-12-31')
    df = pd.DataFrame({'close': [100.0] * len(dates)}, index=dates)
    
    dev, hold = split_holdout(df, years=2)
    
    # Birleşimi girdiye eşit olmalı
    combined = pd.concat([dev, hold])
    assert len(combined) == len(df)
    assert dev.index.max() < hold.index.min()
    
    # Final dönemi son 2 yıl olmalı (2023-01-02 ile başlar)
    assert hold.index.min().strftime('%Y-%m-%d') == '2023-01-02'
    assert dev.index.max().strftime('%Y-%m-%d') == '2022-12-30'


def test_run_batch_holdout_periods(tmp_path):
    '''run_batch final=True ve False parametreleriyle doğru dönem gün sayılarıyla çalışmalıdır.'''
    dates = pd.bdate_range('2020-01-01', '2024-12-31')
    close = pd.Series([100.0] * len(dates), index=dates)
    
    def mock_source(ticker, start, end):
        return pd.DataFrame({'open': close, 'high': close, 'low': close, 'close': close, 'volume': 1000}, index=dates)
    
    db_dev = str(tmp_path / 'dev.sqlite')
    run_batch(
        tickers=['THYAO.IS'],
        strategies=['ma_crossover'],
        start='2020-01-01',
        end='2024-12-31',
        cost_bps=10.0,
        db_path=db_dev,
        source=mock_source,
        final=False
    )
    
    db_final = str(tmp_path / 'final.sqlite')
    run_batch(
        tickers=['THYAO.IS'],
        strategies=['ma_crossover'],
        start='2020-01-01',
        end='2024-12-31',
        cost_bps=10.0,
        db_path=db_final,
        source=mock_source,
        final=True
    )
    
    from stratlab.results.db import load_runs
    df_dev = load_runs(db_dev)
    df_final = load_runs(db_final)
    
    assert df_dev.iloc[0]['period'] == 'gelistirme'
    assert df_final.iloc[0]['period'] == 'final'
    assert df_dev.iloc[0]['n_days'] != df_final.iloc[0]['n_days']


def test_run_batch_n_days_equal_period_lengths(tmp_path):
    """Varsayılan çalışmada n_days geliştirme dönemi, final=True ile final dönemi gün sayısına eşittir."""
    from stratlab.results.db import load_runs

    dates = pd.bdate_range("2020-01-01", "2024-12-31")
    close = pd.Series([100.0 + i * 0.1 for i in range(len(dates))], index=dates)

    def mock_source(ticker, start, end):
        return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1000}, index=dates)

    dev, hold = split_holdout(pd.DataFrame({"close": close}), years=2)
    common = dict(tickers=["AAPL"], strategies=["macd"], start="2020-01-01", end="2024-12-31",
                  cost_bps=10.0, source=mock_source, cache_dir=str(tmp_path / "cache"))
    dev_row = run_batch(db_path=str(tmp_path / "a.sqlite"), **common).iloc[0]
    final_row = run_batch(db_path=str(tmp_path / "b.sqlite"), final=True, **common).iloc[0]

    assert dev_row["n_days"] == len(dev)
    assert final_row["n_days"] == len(hold)
    assert final_row["period"] == "final"
    assert len(load_runs(str(tmp_path / "b.sqlite"))) == 1


def test_short_data_never_leaks_holdout_into_development(tmp_path):
    """2 yıldan kısa veride geliştirme dönemi boştur; run_selected bütün veriye geri dönmez, hata verir."""
    from stratlab.ui.logic import run_selected

    dates = pd.bdate_range("2024-01-01", periods=300)
    close = pd.Series([100.0 + i for i in range(300)], index=dates)
    dev, hold = split_holdout(pd.DataFrame({"close": close}), years=2)
    assert dev.empty
    assert len(hold) == 300

    def mock_source(ticker, start, end):
        return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1000}, index=dates)

    with pytest.raises(ValueError):
        run_selected("AAPL", "macd", "2024-01-01", "2025-03-01", 10.0, source=mock_source,
                     cache_dir=str(tmp_path / "cache"), period="gelistirme")
    full = run_selected("AAPL", "macd", "2024-01-01", "2025-03-01", 10.0, source=mock_source,
                        cache_dir=str(tmp_path / "cache"))
    assert len(full["strat_equity"]) == 300
