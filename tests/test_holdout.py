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
